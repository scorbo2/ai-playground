"""Homing missile: a self-steering rocket that hunts the nearest hazard.

The sixth weapon's world object (game_constants -> "homing missiles" carries
the rationale and every tunable). What the ENTITY owns:

  - its flight law: a rotation toward its lock at the craft's rotation rate,
    a thrust at the craft's acceleration, capped at the craft's max speed.
    Those three numbers are the CRAFT's constants on purpose (the spec hands
    the missile "the same characteristics as the player's ship"), so the
    missile never grows its own private physics;
  - its aim: not the target's current position but a point AHEAD of it along
    the target's travel (spec: homing_missiles_enhancements.md - Target
    tracking). The lead distance scales in direct proportion to BOTH the
    missile-target distance and the target's speed (approaching zero for a
    slow and/or near target), is recomputed every frame, and is wrap-aware -
    a target heading off the left edge can be aimed at on the right side of
    the screen. One gap is as far ahead as it will ever aim (see
    MISSILE_LEAD_MAX_TARGET_SPEED), so a late-level rock that outruns the
    rocket cannot fling the aim point into the next zip code;
  - its own fuel: MISSILE_FUEL_MAX at launch, one unit per thrusting frame
    (the craft's rate), entirely independent of the craft's tank. Missiles
    cannot refuel - a fuel pod they touch still just detonates both. When
    the tank runs dry the missile stops thrusting and coasts to a stop under
    the craft's friction law, warhead still armed;
  - its lock: a plain reference to the asteroid or UFO it is hunting;
  - its launch grace clock (the window in which it cannot hit its own craft);
  - its silhouette: a 20x6 light gray cylinder, drawn rotated to its heading.

What it deliberately does NOT own: who it locks onto, what its impact
destroys, whether that impact scores, and whether the player survives any of
it. That arbitration touches the shared world lists and the score, so it lives
in the game state - the same split the mine and the gravity well use.

Two design notes worth keeping:

  - the missile holds a REFERENCE to its target rather than coordinates. A
    rock's position moves every frame and the rock itself can leave play;
    holding the object means the game state can detect both ("is my target
    still in play?") without the missile ever polling the world;
  - the missile thrusts on every frame it has fuel for, lock or no lock - a
    rocket with nothing to shoot at simply burns straight ahead until its
    tank is gone, then coasts to a stop under the craft's friction law
    (rotation costs no fuel, so a spent missile keeps steering while it
    coasts, the same way the craft can still turn on an empty tank). Its
    fuel - not its patience - is what limits the burn, and it is what keeps
    the thruster SFX loop keyed on ACTUAL burning rather than mere presence:
    see ``GameState._sync_sound_loops``.
"""

import math

import pygame

from game_constants import (
    FUEL_CONSUMPTION_PER_FRAME,
    MISSILE_BODY_COLOR,
    MISSILE_FUEL_MAX,
    MISSILE_LEAD_FACTOR,
    MISSILE_LEAD_MAX_TARGET_SPEED,
    MISSILE_LENGTH,
    MISSILE_OUTLINE_COLOR,
    MISSILE_RADIUS,
    MISSILE_SELF_GRACE,
    MISSILE_WIDTH,
    PLAYER_ACCELERATION,
    PLAYER_FRICTION,
    PLAYER_MAX_SPEED,
    PLAYER_ROTATION_SPEED,
    PLAYER_STALL_SPEED,
)
from position_utils import shortest_delta, torus_distance, wrap_around

# Vertices in the missile's LOCAL frame, defined facing RIGHT (angle 0) and
# rotated to the heading each draw - the same trick the craft's triangle and
# the asteroid polygons use. The nose is chamfered by one width: the box is
# still exactly MISSILE_LENGTH x MISSILE_WIDTH, but a perfectly rectangular
# rocket cannot be told from a stray girder at 8 px/frame, and "which way is
# that thing pointing" is load-bearing information when it is your own missile.
_HALF_LENGTH = MISSILE_LENGTH / 2
_HALF_WIDTH = MISSILE_WIDTH / 2
_MISSILE_POINTS = (
    (_HALF_LENGTH, 0.0),
    (_HALF_LENGTH - MISSILE_WIDTH, _HALF_WIDTH),
    (-_HALF_LENGTH, _HALF_WIDTH),
    (-_HALF_LENGTH, -_HALF_WIDTH),
    (_HALF_LENGTH - MISSILE_WIDTH, -_HALF_WIDTH),
)


def rank_targets_by_distance(x: float, y: float, candidates: list,
                             width: int, height: int) -> list:
    """Target candidates sorted NEAREST FIRST, by wrap-aware distance.

    "Nearest" is defined by ``torus_distance`` (spec: Homing Missiles -
    "Targeting should be wrap-aware"), so a craft 5 px off the left edge
    locks onto the rock 5 px off the right edge rather than the one two
    screen-widths away in raw coordinates. Center-to-center, like every other
    proximity rule in the game; stable for equal distances, so a tie keeps the
    caller's list order instead of scattering locks frame to frame.
    """
    return sorted(candidates,
                  key=lambda obj: torus_distance(x, y, obj.x, obj.y,
                                                 width, height))


def lead_point(target, distance: float, width: int, height: int) -> tuple:
    """The wrap-aware point a missile should steer at for this frame.

    ``target`` is the lock itself - anything carrying x/y/vx/vy (asteroids do;
    UFO exposes the pair as read-only properties for exactly this call).
    ``distance`` is the caller's wrap-aware missile-target gap, which is what
    makes the lead shrink as the rocket closes.

    Geometrically: the target's position offset along its velocity by the LEAD
    DISTANCE (spec: homing_missiles_enhancements.md - Target tracking). The
    spec calls for a simple scaling function direct-proportional to BOTH that
    distance and the target's speed, so

        lead_distance = distance * target_speed * MISSILE_LEAD_FACTOR

    and the velocity vector supplies the direction for free. Target speeds
    above MISSILE_LEAD_MAX_TARGET_SPEED are clamped to it, which keeps the
    lead at or below one gap - the raw formula hands a level-20 rock an aim
    point further ahead than the intercept it is meant to estimate (see the
    constant for the reasoning).

    A stationary target gets an aim point at its own center, a slow or very
    near target approaches that same limit, and a fast, far target gets one up
    to a full gap ahead of its nose. The result is wrapped onto the screen
    before the bearing math sees it: a target heading off the right edge can
    yield an aim point on the LEFT, which is the whole point of wrap-aware
    targeting.
    """
    speed = math.hypot(target.vx, target.vy)
    if speed <= 0.0:
        return wrap_around(target.x, target.y, 0.0, width, height)
    lead = (distance * min(speed, MISSILE_LEAD_MAX_TARGET_SPEED)
            * MISSILE_LEAD_FACTOR)
    # Unit velocity scaled to the lead. Below the ceiling this reduces
    # algebraically to the plain ``velocity * distance * MISSILE_LEAD_FACTOR``
    # of the spec formula; and because min(speed, ceiling) <= speed, this
    # division can never blow up however slowly the target creeps along.
    offset = lead / speed
    return wrap_around(target.x + target.vx * offset,
                       target.y + target.vy * offset, 0.0, width, height)


class HomingMissile:
    """One in-flight missile: heading, thrust, fuel, lock, and launch grace."""

    def __init__(self, x: float, y: float, vx: float, vy: float,
                 angle: float, grace_frames: int = MISSILE_SELF_GRACE):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        # Screen-angle degrees (0 = +X, positive toward +Y), the convention
        # the craft, the asteroids, and the UFOs all share.
        self.angle = float(angle) % 360.0
        # Bounding circle for EVERY collision check (see game_constants).
        self.radius = MISSILE_RADIUS
        # The asteroid or UFO this missile is hunting; None until the game
        # state's targeting pass assigns one (and again whenever it dies).
        self.target = None
        # Frames left in which this missile may not hit its own craft. Every
        # OTHER impact is live from launch, grace included (spec).
        self.grace_frames = grace_frames
        # This missile's OWN tank (spec: homing_missiles_enhancements.md -
        # Fuel limit): half the craft's fresh-game fuel, and not one unit of
        # the craft's own. Launching never subtracts from the craft, and a
        # missile cannot refuel - a fuel pod it touches still just detonates
        # both under the usual collision rules.
        self.fuel = MISSILE_FUEL_MAX
        self._thrusting = False

    # ------------------------------------------------------------- simulation

    @property
    def in_grace(self) -> bool:
        """True while this missile may not touch its own craft."""
        return self.grace_frames > 0

    @property
    def thrusting(self) -> bool:
        """True iff this missile burned this frame (equivalently: it had
        fuel left when the frame began). The owning state feeds it to the
        shared thruster SFX loop and the exhaust puffs; it is False before
        the first ``update()`` and from the frame the tank runs dry onward -
        a spent missile coasts silently (spec: Fuel limit)."""
        return self._thrusting

    @property
    def rear_offset(self) -> float:
        """Distance from the missile's center to its tail, i.e. where the
        exhaust comes out (half the cylinder's length)."""
        return _HALF_LENGTH

    def lock_onto(self, target) -> None:
        """Assign (or re-assign) the hunt target. Passing None leaves the
        missile flying straight on its current heading until the next
        targeting pass - which is what a field with nothing left in it looks
        like, and it resolves itself the moment something appears."""
        self.target = target

    def update(self, width: int, height: int) -> None:
        """Advance one frame: steer at the lock's lead point, burn (or coast
        on an empty tank), move, wrap."""
        if self.target is not None:
            aim_x, aim_y = self._aim_point(self.target, width, height)
            self._steer_toward(aim_x, aim_y, width, height)
        self._propel()
        self.x += self.vx
        self.y += self.vy
        self.x, self.y = wrap_around(self.x, self.y, self.radius,
                                     width, height)
        if self.grace_frames > 0:
            self.grace_frames -= 1

    def _aim_point(self, target, width: int, height: int) -> tuple:
        """Where to steer at this frame: the target's lead point (see
        ``lead_point``), scaled by THIS frame's missile-target distance so
        the lead shrinks as the two close - the spec's dynamic update comes
        free of per-frame steering."""
        distance = torus_distance(self.x, self.y, target.x, target.y,
                                  width, height)
        return lead_point(target, distance, width, height)

    def _steer_toward(self, target_x: float, target_y: float,
                      width: int, height: int) -> None:
        """Turn at most one frame's rotation toward the aim point, the SHORT
        way round, along the wrap-aware bearing (an aim point across the
        seam is approached through the seam, not the long way around the
        screen)."""
        dx = shortest_delta(target_x - self.x, width)
        dy = shortest_delta(target_y - self.y, height)
        if math.hypot(dx, dy) <= 1e-9:
            return  # coincident: no bearing to steer by (and it is already
                    # touching whatever it is on top of, so contact resolves)
        desired = math.degrees(math.atan2(dy, dx))
        # Signed shortest turn from the current heading, folded to [-180,180).
        error = (desired - self.angle + 180.0) % 360.0 - 180.0
        turn = max(-PLAYER_ROTATION_SPEED, min(PLAYER_ROTATION_SPEED, error))
        self.angle = (self.angle + turn) % 360.0

    def _propel(self) -> None:
        """Burn fuel to accelerate along the heading - or, once the tank is
        empty, coast to a stop under the craft's friction law (spec: Fuel
        limit: "subject to the same gradual slowing and stopping rules as
        the player craft").

        Consumption happens AFTER the burn, exactly like the craft's own
        bookkeeping (``PlayerCraft.update``): the frame that empties the tank
        was still a thrust frame; the next one cannot be.

        The clamp is the defensive part: today's constants (a 600 unit tank,
        1 unit/frame) drain it to exactly zero, but the day either goes
        fractional an unclamped burn leaves a NEGATIVE tank behind, and
        "fuel > 0" is precisely the predicate the thruster gate reads.
        """
        if self.fuel > 0:
            self._thrust()
            self.fuel = max(0, self.fuel - FUEL_CONSUMPTION_PER_FRAME)
            self._thrusting = True
            return
        self._apply_friction()
        self._thrusting = False

    def _apply_friction(self) -> None:
        """The craft's coasting law, verbatim (``PlayerCraft._apply_friction``):
        decay the velocity every frame, then snap to a clean stop under the
        stall threshold so a spent missile parks instead of creeping."""
        self.vx *= PLAYER_FRICTION
        self.vy *= PLAYER_FRICTION
        if math.hypot(self.vx, self.vy) < PLAYER_STALL_SPEED:
            self.vx = 0.0
            self.vy = 0.0

    def _thrust(self) -> None:
        """Accelerate along the heading, capped at the craft's max speed -
        the identical law to ``PlayerCraft._thrust``. No friction on top:
        friction is what the craft (and now this missile) applies when the
        thruster is OFF, never while burning."""
        rad = math.radians(self.angle)
        self.vx += math.cos(rad) * PLAYER_ACCELERATION
        self.vy += math.sin(rad) * PLAYER_ACCELERATION
        speed = math.hypot(self.vx, self.vy)
        if speed > PLAYER_MAX_SPEED:
            scale = PLAYER_MAX_SPEED / speed
            self.vx *= scale
            self.vy *= scale

    # ------------------------------------------------------------- collision

    def touching(self, cx: float, cy: float, radius: float,
                 width: int, height: int) -> bool:
        """Wrap-aware contact with this missile's bounding circle."""
        return (torus_distance(self.x, self.y, cx, cy, width, height)
                <= self.radius + radius)

    # ------------------------------------------------------------------ draw

    def draw(self, screen: pygame.Surface) -> None:
        rad = math.radians(self.angle)
        cos_a, sin_a = math.cos(rad), math.sin(rad)
        points = [
            (int(round(self.x + px * cos_a - py * sin_a)),
             int(round(self.y + px * sin_a + py * cos_a)))
            for px, py in _MISSILE_POINTS
        ]
        pygame.draw.polygon(screen, MISSILE_BODY_COLOR, points)
        pygame.draw.polygon(screen, MISSILE_OUTLINE_COLOR, points, width=1)
