"""Unit tests for the homing missile weapon (spec: homing_missiles.md).

Run from the project root with:

    python3 -m unittest discover -s tests -v

The tests use lightweight fakes for the world objects the missile rules touch
(to every collision check in this game an asteroid is "a thing with x, y,
radius"), plus a stub app, so no mixer or window is needed for the rules. The
two tests that do want a real surface ask pygame for one under the dummy video
driver, which the module selects before pygame loads.
"""

import math
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402  (sys.path + SDL env must be set up first)

import states.game as game_module  # noqa: E402
from entities.gravity_well import GravityWell  # noqa: E402
from entities.mine import ShrapnelMine  # noqa: E402
from entities.missile import (HomingMissile, lead_point,
                              rank_targets_by_distance)  # noqa: E402
from entities.powerup import Powerup  # noqa: E402
from entities.projectile import CannonProjectile  # noqa: E402
from game_constants import (  # noqa: E402
    DODGER_BLUE,
    FRIENDLY_FIRE_MESSAGE,
    FUEL_CONSUMPTION_PER_FRAME,
    FUEL_MAX,
    LIGHT_GRAY,
    MISSILE_BODY_COLOR,
    MISSILE_FUEL_MAX,
    MISSILE_LABEL_COLOR,
    MISSILE_LEAD_FACTOR,
    MISSILE_LEAD_MAX_TARGET_SPEED,
    MISSILE_LENGTH,
    MISSILE_RADIUS,
    MISSILE_SALVO_LATERAL_OFFSET,
    MISSILE_LEVEL_SPECS,
    MISSILE_SELF_GRACE,
    MISSILE_WIDTH,
    POWERUP_LETTERS,
    PLAYER_FRICTION,
    PLAYER_MAX_SPEED,
    PLAYER_ROTATION_SPEED,
    PLAYER_SHAPE_HEIGHT,
)
from sound import SFX_MISSILE_LAUNCH, SFX_THRUSTERS  # noqa: E402
from states.game import GameState  # noqa: E402
from weapons import HomingMissiles, make_weapon  # noqa: E402

SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
MISSILE_WEAPON_NAME = "Homing missiles"


# --------------------------------------------------------------------- fakes

class FakeScreen:
    def __init__(self, width=SCREEN_WIDTH, height=SCREEN_HEIGHT):
        self._size = (width, height)

    def get_size(self):
        return self._size


class FakeStarfield:
    """The app owns the starfield; the state only ever draws it."""

    def draw(self, screen):
        pass


class FakeSound:
    def __init__(self):
        self.played = []
        self.active_loops = set()

    def play(self, name):
        self.played.append(name)

    def set_active_loops(self, names):
        self.active_loops = set(names)

    def stop_loops(self):
        self.set_active_loops(frozenset())


class FakeApp:
    """Everything GameState asks of the app shell, minus pygame itself."""

    def __init__(self):
        self.screen = FakeScreen()
        self.sound = FakeSound()
        self.starfield = FakeStarfield()
        self.debug_mode = True
        self.sound_on = True
        self.game_over_message = "NOT CALLED"

    def to_game_over(self, special_message=None):
        self.game_over_message = special_message


class FakeAsteroid:
    """x/y/radius - plus a split() that reports how often it was called.

    vx/vy are settable because the missile's lead targeting reads the velocity
    of whatever it is locked onto; drifting rocks are the normal case, so the
    fake carries them as plain attributes just like the real asteroid does.
    """

    def __init__(self, x, y, radius=40.0, vx=0.0, vy=0.0):
        self.x = float(x)
        self.y = float(y)
        self.radius = float(radius)
        self.vx = float(vx)
        self.vy = float(vy)
        self.split_calls = 0

    def split(self):
        self.split_calls += 1
        return [FakeAsteroid(self.x, self.y, self.radius / 1.5)]

    def update(self, width, height):
        """Stationary rock: the frame-order tests only need it to survive a
        tick without drifting out from under the thing aimed at it."""


class FakeUfo:
    """x/y/radius plus the vx/vy pair the real UFO exposes as read-only
    properties - a saucer is a lockable target, and a missile driven against
    one has to be able to read its velocity exactly as it reads a rock's."""

    def __init__(self, x, y, radius=60.0, vx=0.0, vy=0.0):
        self.x = float(x)
        self.y = float(y)
        self.radius = float(radius)
        self.vx = float(vx)
        self.vy = float(vy)


class FakePowerup:
    def __init__(self, x, y, in_grace=False, radius=20.0):
        self.x = float(x)
        self.y = float(y)
        self.radius = float(radius)
        self.in_grace = in_grace


class FakeCraft:
    """Just enough craft for the weapon's launch geometry."""

    def __init__(self, x=400.0, y=300.0, angle=0.0, vx=0.0, vy=0.0):
        self.x = x
        self.y = y
        self.angle = angle
        self.vx = vx
        self.vy = vy


# --------------------------------------------------------------- weapon tests

class HomingMissilesWeaponTest(unittest.TestCase):

    def setUp(self):
        # A craft facing +X at the screen center, drifting at (1, 2).
        self.craft = FakeCraft(x=400.0, y=300.0, angle=0.0, vx=1.0, vy=2.0)

    def test_on_press_withReadyWeapon_shouldLaunchOneRocketFromTheTip(self):
        # GIVEN a power-1 missile weapon
        weapon = HomingMissiles(power_level=1)
        missiles = []

        # WHEN fire is pressed, THEN one unlocked rocket appears at the
        # craft's TIP on its heading, carrying the craft's velocity:
        self.assertTrue(weapon.on_press(self.craft, missiles))
        self.assertEqual(1, len(missiles))
        missile = missiles[0]
        self.assertIsNone(missile.target)
        self.assertAlmostEqual(400.0 + PLAYER_SHAPE_HEIGHT / 2, missile.x,
                               places=6)
        self.assertAlmostEqual(300.0, missile.y, places=6)
        self.assertAlmostEqual(0.0, missile.angle, places=6)
        self.assertAlmostEqual(1.0, missile.vx)
        self.assertAlmostEqual(2.0, missile.vy)

    def test_on_press_withinReloadWindow_shouldSpawnNothingAndReportBlocked(
            self):
        # GIVEN a power-1 weapon (90-frame reload) that has just fired
        weapon = HomingMissiles(power_level=1)
        missiles = []
        weapon.on_press(self.craft, missiles)

        # WHEN 89 frames pass with the bar hammered every frame, THEN every
        # press is blocked and no further rocket appears (a blocked press is
        # not an activation, so it must neither spawn nor score):
        for _ in range(89):
            weapon.update(space_held=True)
            self.assertFalse(weapon.on_press(self.craft, missiles))
        self.assertEqual(1, len(missiles))

        # WHEN the 90th frame arrives, THEN the next press fires again:
        weapon.update(space_held=True)
        self.assertTrue(weapon.on_press(self.craft, missiles))
        self.assertEqual(2, len(missiles))

    def test_on_press_atPower2_shouldReloadEvery30Frames(self):
        # GIVEN a power-2 weapon that has just fired
        weapon = HomingMissiles(power_level=2)
        missiles = []
        weapon.on_press(self.craft, missiles)
        self.assertEqual(1, weapon.missiles_per_launch)

        # WHEN 29 frames pass, THEN it is still reloading; the 30th frees it:
        for _ in range(29):
            weapon.update(space_held=False)
        self.assertTrue(weapon.reloading)
        weapon.update(space_held=False)
        self.assertFalse(weapon.reloading)
        self.assertTrue(weapon.on_press(self.craft, missiles))
        self.assertEqual(2, len(missiles))

    def test_on_press_atPower3_shouldLaunchTwoRocketsSideBySideOnAS30FrameCadence(
            self):
        # GIVEN a power-3 weapon and a craft facing +X
        weapon = HomingMissiles(power_level=3)
        missiles = []

        # WHEN one press lands, THEN TWO rockets appear, spaced one per side
        # of the ship's axis rather than stacked on the same pixel:
        self.assertTrue(weapon.on_press(self.craft, missiles))
        self.assertEqual(2, len(missiles))
        self.assertAlmostEqual(2 * MISSILE_SALVO_LATERAL_OFFSET,
                               abs(missiles[0].y - missiles[1].y), places=6)
        self.assertAlmostEqual(415.0, missiles[0].x, places=6)  # shared tip
        self.assertAlmostEqual(415.0, missiles[1].x, places=6)
        self.assertEqual(30, weapon.reload_frames)

    def test_on_press_atPower4_shouldHalveTheReloadTo15Frames(self):
        # GIVEN a power-4 weapon
        weapon = HomingMissiles(power_level=4)

        # THEN the table says 15 frames between launches, two rockets each:
        self.assertEqual(15, weapon.reload_frames)
        self.assertEqual(2, weapon.missiles_per_launch)
        self.assertEqual((2, 15), MISSILE_LEVEL_SPECS[3])
        self.assertEqual((2, 15), MISSILE_LEVEL_SPECS[4])  # L5 keeps the pace

    def test_on_press_repeatedlyWithoutWaiting_shouldSpawnOnlyOneRocket(self):
        # GIVEN a power-1 weapon and a player mashing the bar for 60 frames
        weapon = HomingMissiles(power_level=1)
        missiles = []
        successes = 0
        for _ in range(60):
            if weapon.on_press(self.craft, missiles):
                successes += 1
            weapon.update(space_held=True)

        # THEN only the first press ever counted:
        self.assertEqual(1, successes)
        self.assertEqual(1, len(missiles))

    def test_resetActive_withLevelAdvance_shouldStayUsable(self):
        # GIVEN a mid-reload weapon (its missiles are swept, the weapon lives
        # on through the level change)
        weapon = HomingMissiles(power_level=2)
        weapon.on_press(self.craft, [])

        # THEN the level sweep is a harmless no-op and the reload state is
        # still the weapon's own to report:
        weapon.reset_active()
        self.assertTrue(weapon.reloading)
        self.assertEqual(2, weapon.power())

    def test_hudIdentity_shouldBeDodgerBlue(self):
        # GIVEN the weapon class
        # THEN its HUD/powerup identity is the spec's dodger blue, and the
        # missile BODY is light gray (they must never be confused):
        self.assertEqual(DODGER_BLUE, HomingMissiles.LABEL_COLOR)
        self.assertEqual(MISSILE_LABEL_COLOR, HomingMissiles.LABEL_COLOR)
        self.assertEqual(LIGHT_GRAY, MISSILE_BODY_COLOR)
        self.assertEqual(MISSILE_WEAPON_NAME, HomingMissiles.NAME)


def _painted_span(surface):
    """(width, height, colors) of everything a draw call put on ``surface`` -
    the honest way to check a rotated polygon actually landed where the spec
    says it should (inclusive pixel counts, so a 20 px body measures 20-21)."""
    xs, ys, colors = [], [], set()
    for y in range(surface.get_height()):
        for x in range(surface.get_width()):
            rgb = surface.get_at((x, y))[:3]
            if rgb != (0, 0, 0):
                xs.append(x)
                ys.append(y)
                colors.add(rgb)
    return (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1, colors)


# --------------------------------------------------------------- entity tests

class HomingMissileEntityTest(unittest.TestCase):

    def test_update_withTargetDeadAhead_shouldReachAndNeverExceedCraftMaxSpeed(
            self):
        # GIVEN a parked missile with a target straight along its heading
        missile = HomingMissile(x=100.0, y=100.0, vx=0.0, vy=0.0, angle=0.0)
        missile.lock_onto(FakeAsteroid(x=500.0, y=100.0))

        # WHEN it burns for 30 frames, THEN it hit the craft's 8 px/frame
        # ceiling (0.3 px/frame^2 reaches 9 in 30 frames, so the cap bit):
        for _ in range(30):
            missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertAlmostEqual(PLAYER_MAX_SPEED,
                               math.hypot(missile.vx, missile.vy), places=6)

        # WHEN it burns for another 300 - including the frames it spends
        # wheeling around after overshooting - THEN it never breaks the cap:
        for _ in range(300):
            missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
            self.assertLessEqual(math.hypot(missile.vx, missile.vy),
                                 PLAYER_MAX_SPEED + 1e-9)

    def test_update_withTargetBehind_shouldTurnAtMostTheCraftRotationRate(
            self):
        # GIVEN a missile facing +X with its target directly astern
        missile = HomingMissile(x=400.0, y=300.0, vx=0.0, vy=0.0, angle=0.0)
        missile.lock_onto(FakeAsteroid(x=100.0, y=300.0))
        previous_angle = missile.angle

        # WHEN 120 frames pass, THEN no single frame turned it faster than
        # the craft's 5 degrees per frame...
        for _ in range(120):
            missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
            turned = (missile.angle - previous_angle + 180.0) % 360.0 - 180.0
            self.assertLessEqual(abs(turned), PLAYER_ROTATION_SPEED + 1e-9)
            previous_angle = missile.angle

        # ...and given enough of them it completes the 180-degree turn and is
        # hunting the target. The tolerance is one frame's turn: it overshoots
        # the (uncolliding) target and starts wheeling after it, which is the
        # missile behaving correctly, not a test failure.
        bearing = math.degrees(math.atan2(300.0 - missile.y, 100.0 - missile.x))
        self.assertLess(
            abs((missile.angle - bearing + 180.0) % 360.0 - 180.0),
            PLAYER_ROTATION_SPEED + 1e-9)

    def test_update_withTargetAcrossTheWrap_shouldSteerTheShortWayRound(self):
        # GIVEN a missile 5 px off the left edge and a target 5 px off the
        # right, both facing +X (the LONG way to that rock)
        missile = HomingMissile(x=5.0, y=300.0, vx=0.0, vy=0.0, angle=0.0)
        missile.lock_onto(FakeAsteroid(x=795.0, y=300.0))

        # WHEN one frame passes, THEN it turned toward 180 degrees - through
        # the seam at 10 px, not 790 px across the open field:
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertAlmostEqual(355.0, missile.angle, places=6)

    def test_update_withNoTarget_shouldKeepBurningStraightAndWrap(self):
        # GIVEN a missile already at top speed, heading +X, nothing to hunt
        missile = HomingMissile(x=790.0, y=300.0, vx=PLAYER_MAX_SPEED,
                                vy=0.0, angle=0.0)

        # WHEN several frames pass, THEN it never coasts to a stop and it
        # re-enters from the left edge rather than leaving the field:
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertAlmostEqual(PLAYER_MAX_SPEED, missile.vx, places=6)
        for _ in range(3):
            missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertGreater(missile.x, 0.0)
        self.assertLess(missile.x, 790.0)

    def test_in_grace_shouldExpireAfterExactlyThirtyFrames(self):
        # GIVEN a just-launched missile
        missile = HomingMissile(x=100.0, y=100.0, vx=0.0, vy=0.0, angle=0.0)
        self.assertTrue(missile.in_grace)

        # WHEN 29 frames pass, THEN it is still graced; the 30th ends it:
        for _ in range(MISSILE_SELF_GRACE - 1):
            missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
            self.assertTrue(missile.in_grace)
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertFalse(missile.in_grace)

    def test_touching_shouldUseTheTenPixelBoundingCircleWrapAware(self):
        # GIVEN a missile at the middle of the field and one 5 px off the
        # left edge
        mid_field = HomingMissile(x=400.0, y=300.0, vx=0.0, vy=0.0, angle=0.0)
        at_the_seam = HomingMissile(x=5.0, y=300.0, vx=0.0, vy=0.0, angle=0.0)

        # THEN contact is bounding-circle to bounding-circle (MISSILE_RADIUS
        # = half the 20 px length), measured across the wrap too:
        self.assertEqual(MISSILE_LENGTH / 2, MISSILE_RADIUS)
        self.assertTrue(mid_field.touching(400.0 + MISSILE_RADIUS, 300.0, 0.0,
                                           SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertFalse(mid_field.touching(400.0 + MISSILE_RADIUS + 0.5,
                                            300.0, 0.0,
                                            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertTrue(at_the_seam.touching(795.0, 300.0, 0.0,
                                             SCREEN_WIDTH, SCREEN_HEIGHT))

    def test_thrusting_shouldReportTheFrameItBurned(self):
        # GIVEN a missile that has not been advanced yet
        missile = HomingMissile(x=10.0, y=10.0, vx=0.0, vy=0.0, angle=0.0)

        # WHEN it advances, THEN it reports burning - a fresh missile still
        # has fuel, which is what the shared thruster loop listens for:
        self.assertFalse(missile.thrusting)
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertTrue(missile.thrusting)

    def test_update_withTargetMovingAcrossItsFlightPath_shouldSteerAtTheLeadPoint(
            self):
        # GIVEN a missile at (200, 300) facing +X and a target at (500, 300)
        # drifting in +Y at 4 px/frame: the target's CURRENT position is
        # dead ahead (zero bearing error), but its lead point is below it -
        # distance 300 -> lead = 4 * 300 * (1/8) = 150 -> aim (500, 450)
        missile = HomingMissile(x=200.0, y=300.0, vx=0.0, vy=0.0, angle=0.0)
        target = FakeAsteroid(x=500.0, y=300.0, vy=4.0)
        missile.lock_onto(target)

        # WHEN one frame passes, THEN the missile has turned one frame's
        # worth toward the LEAD point's bearing (~26.57 degrees) instead of
        # staying put on the target's current position, which would carry
        # zero error and never move the nose at all:
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertAlmostEqual(PLAYER_ROTATION_SPEED, missile.angle,
                               places=6)

    def test_aim_point_asTheMissileClosesIn_shouldShrinkTheLead(self):
        # GIVEN a target drifting in +X at 4 px/frame, observed from two
        # distances by two otherwise identical missiles (one closing in)
        target = FakeAsteroid(x=500.0, y=300.0, vx=4.0)
        far_missile = HomingMissile(x=100.0, y=300.0, vx=0.0, vy=0.0,
                                    angle=0.0)
        near_missile = HomingMissile(x=300.0, y=300.0, vx=0.0, vy=0.0,
                                     angle=0.0)

        # WHEN each computes its aim point, THEN the closer missile leads
        # LESS - the spec's dynamic update: the lead is recomputed every
        # frame from that frame's own distance:
        far_lead = (far_missile._aim_point(target, SCREEN_WIDTH,
                                           SCREEN_HEIGHT)[0] - 500.0)
        near_lead = (near_missile._aim_point(target, SCREEN_WIDTH,
                                             SCREEN_HEIGHT)[0] - 500.0)
        self.assertAlmostEqual(4.0 * 400.0 * MISSILE_LEAD_FACTOR, far_lead,
                               places=6)
        self.assertAlmostEqual(2.0 * near_lead, far_lead, places=6)

    def test_draw_shouldPaintATwentyBySixLightGrayCylinderThatRotates(self):
        # GIVEN a blank surface and a missile facing +X, then one facing +Y
        pygame.display.init()
        sideways = pygame.Surface((80, 80))
        sideways.fill((0, 0, 0))
        HomingMissile(x=40.0, y=40.0, vx=0.0, vy=0.0,
                      angle=0.0).draw(sideways)
        upright = pygame.Surface((80, 80))
        upright.fill((0, 0, 0))
        HomingMissile(x=40.0, y=40.0, vx=0.0, vy=0.0,
                      angle=90.0).draw(upright)

        # THEN the painted silhouette is the spec's 20 x 6 (allowing a pixel
        # of rasterization on each axis), in light gray...
        x_span, y_span, colors = _painted_span(sideways)
        self.assertIn(x_span, (MISSILE_LENGTH, MISSILE_LENGTH + 1))
        self.assertIn(y_span, (MISSILE_WIDTH, MISSILE_WIDTH + 1))
        self.assertIn(LIGHT_GRAY, colors)

        # ...and it rotates with the heading rather than staying a horizontal
        # bar (the player has to be able to read which way it is going):
        rotated_x, rotated_y, _colors = _painted_span(upright)
        self.assertIn(rotated_y, (MISSILE_LENGTH, MISSILE_LENGTH + 1))
        self.assertIn(rotated_x, (MISSILE_WIDTH, MISSILE_WIDTH + 1))

    def test_construction_shouldMatchTheSpecGeometry(self):
        # GIVEN a fresh missile
        missile = HomingMissile(x=0.0, y=0.0, vx=0.0, vy=0.0, angle=0.0)

        # THEN the spec's numbers hold: 20 px long, 6 px wide, exhaust out of
        # its OWN tail (half a length aft), not the craft's base:
        self.assertAlmostEqual(MISSILE_LENGTH / 2, missile.rear_offset)
        self.assertEqual(6, MISSILE_WIDTH)
        self.assertIsNone(missile.target)


class HomingMissileFuelTest(unittest.TestCase):
    """The per-missile tank (spec: homing_missiles_enhancements.md - Fuel
    limit): FUEL_MAX/2 at launch, the craft's consumption rate, the craft's
    coasting law once it is empty, and the warhead that stays armed."""

    def test_construction_shouldStartWithHalfTheCraftsFreshGameFuel(self):
        # GIVEN a fresh missile
        missile = HomingMissile(x=0.0, y=0.0, vx=0.0, vy=0.0, angle=0.0)

        # THEN its tank holds exactly half the craft's fresh-game fuel -
        # its own independent supply, not a view onto the craft's tank:
        self.assertEqual(FUEL_MAX / 2, missile.fuel)
        self.assertEqual(MISSILE_FUEL_MAX, missile.fuel)

    def test_update_withFuelRemaining_shouldConsumeOneUnitPerThrustFrame(self):
        # GIVEN a fresh missile with a full tank
        missile = HomingMissile(x=100.0, y=100.0, vx=0.0, vy=0.0, angle=0.0)

        # WHEN one frame passes, THEN one unit was burned at the craft's
        # rate and the missile reports burning:
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertEqual(MISSILE_FUEL_MAX - FUEL_CONSUMPTION_PER_FRAME,
                         missile.fuel)
        self.assertTrue(missile.thrusting)

    def test_update_withExactlyOneUnitLeft_shouldBurnThatFrameThenGoSilent(self):
        # GIVEN a missile with exactly one frame of fuel remaining
        missile = HomingMissile(x=100.0, y=100.0, vx=0.0, vy=0.0, angle=0.0)
        missile.fuel = FUEL_CONSUMPTION_PER_FRAME

        # WHEN the frame that empties the tank passes, THEN it still BURNED
        # (the craft's own bookkeeping: the emptying frame was a thrust
        # frame); the NEXT frame it only coasts:
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertEqual(0, missile.fuel)
        self.assertTrue(missile.thrusting)
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertFalse(missile.thrusting)

    def test_update_withLessThanOneFramesWorthOfFuel_shouldBurnItAndClampTheTankAtZero(
            self):
        # GIVEN a tank holding a fractional sliver of fuel - impossible with
        # today's whole-unit constants, one FUEL_MAX tuning change away from
        # very possible
        missile = HomingMissile(x=100.0, y=100.0, vx=0.0, vy=0.0, angle=0.0)
        missile.fuel = FUEL_CONSUMPTION_PER_FRAME / 2

        # WHEN it burns, THEN the frame still counts as thrusting, and the
        # tank lands on EXACTLY zero: a negative tank would leave the
        # "fuel > 0" gate reporting a rocket that burnt out as still lit:
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertTrue(missile.thrusting)
        self.assertEqual(0, missile.fuel)

        # AND the following frame coasts, as any empty tank does:
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertFalse(missile.thrusting)

    def test_update_thrustingEveryFrame_shouldBurnOutAfterExactlyHalfACraftTankOfFrames(
            self):
        # GIVEN a fresh missile allowed to thrust on every single frame
        missile = HomingMissile(x=100.0, y=100.0, vx=0.0, vy=0.0, angle=0.0)
        burn_frames = MISSILE_FUEL_MAX // FUEL_CONSUMPTION_PER_FRAME

        # WHEN exactly that many frames pass, THEN the tank is drained and
        # the LAST of them still burned (the fuel limit, counted end to end:
        # half a craft tank, the craft's burn rate, no refill):
        for _ in range(burn_frames):
            missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertEqual(0, missile.fuel)
        self.assertTrue(missile.thrusting)

        # ...and one frame more, the rocket is coasting:
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertFalse(missile.thrusting)

    def test_update_withEmptyTank_shouldOnlyEverLoseSpeed(self):
        # GIVEN a spent missile still moving at 4 px/frame
        missile = HomingMissile(x=100.0, y=300.0, vx=4.0, vy=0.0, angle=0.0)
        missile.fuel = 0

        # WHEN coast frames pass, THEN the speed never rises by even a float
        # hair - no thrust, no max-speed re-cap, nothing to re-energise it.
        # (Its nose still turns toward its lock, but rotation costs no fuel
        # and, here, moves nothing.)
        previous_speed = 4.0
        for _ in range(50):
            missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
            speed = math.hypot(missile.vx, missile.vy)
            self.assertLessEqual(speed, previous_speed + 1e-12)
            previous_speed = speed

    def test_update_withEmptyTank_shouldCoastUnderTheCraftsFrictionLaw(self):
        # GIVEN a spent missile coasting at 4 px/frame in +X
        missile = HomingMissile(x=100.0, y=100.0, vx=4.0, vy=0.0, angle=0.0)
        missile.fuel = 0

        # WHEN one frame passes, THEN no thrust was applied - just the
        # craft's friction multiplier on the velocity it already had:
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertFalse(missile.thrusting)
        self.assertAlmostEqual(4.0 * PLAYER_FRICTION, missile.vx, places=6)
        self.assertEqual(0.0, missile.vy)

    def test_update_withEmptyTank_shouldEventuallyStallCompletely(self):
        # GIVEN a spent missile coasting at full speed on a diagonal
        missile = HomingMissile(x=100.0, y=100.0,
                                vx=PLAYER_MAX_SPEED, vy=6.0, angle=0.0)
        missile.fuel = 0

        # WHEN enough frames pass for the friction to do its work, THEN the
        # missile has stopped cleanly at zero velocity (the craft's stall
        # snap, not an endless creep):
        for _ in range(600):
            missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertEqual(0.0, missile.vx)
        self.assertEqual(0.0, missile.vy)

    def test_update_withEmptyTankAndZeroVelocity_shouldStayPutSilently(self):
        # GIVEN a spent, stopped missile
        missile = HomingMissile(x=100.0, y=100.0, vx=0.0, vy=0.0, angle=0.0)
        missile.fuel = 0
        before = (missile.x, missile.y)

        # WHEN frames pass, THEN it neither moves nor reports burning - it
        # is parked, waiting for something to fly into it:
        for _ in range(3):
            missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertEqual(before, (missile.x, missile.y))
        self.assertFalse(missile.thrusting)


class LeadTargetingTest(unittest.TestCase):
    """The aim-point math (spec: homing_missiles_enhancements.md - Target
    tracking): lead_distance = distance * target_speed * MISSILE_LEAD_FACTOR,
    applied along the target's velocity, wrap-aware, and ceilinged at one
    gap's worth of lead (MISSILE_LEAD_MAX_TARGET_SPEED)."""

    def test_lead_point_withStationaryTarget_shouldReturnTheTargetPosition(self):
        # GIVEN a target with no velocity, 300 px from its missile
        target = FakeAsteroid(x=500.0, y=300.0)

        # WHEN the aim point is computed, THEN it collapses onto the target
        # itself (the old behavior in the limit of zero lead):
        point = lead_point(target, distance=300.0,
                           width=SCREEN_WIDTH, height=SCREEN_HEIGHT)
        self.assertEqual((500.0, 300.0), point)

    def test_lead_point_withMovingTarget_shouldScaleDirectlyWithTargetSpeed(self):
        # GIVEN two targets 300 px out, one drifting at 2 and one at 4
        # px/frame in +X
        slow = lead_point(FakeAsteroid(x=500.0, y=300.0, vx=2.0),
                          distance=300.0, width=SCREEN_WIDTH,
                          height=SCREEN_HEIGHT)
        fast = lead_point(FakeAsteroid(x=500.0, y=300.0, vx=4.0),
                          distance=300.0, width=SCREEN_WIDTH,
                          height=SCREEN_HEIGHT)

        # THEN the faster target's aim point is exactly TWICE as far ahead,
        # at the spec's distance * speed * factor:
        self.assertAlmostEqual(2.0 * 300.0 * MISSILE_LEAD_FACTOR,
                               slow[0] - 500.0, places=6)
        self.assertAlmostEqual(2 * (slow[0] - 500.0), fast[0] - 500.0,
                               places=6)

    def test_lead_point_withFarTarget_shouldLeadFurtherThanANearTarget(self):
        # GIVEN the same target speed observed at two different distances
        near = lead_point(FakeAsteroid(x=500.0, y=300.0, vx=4.0),
                          distance=100.0, width=SCREEN_WIDTH,
                          height=SCREEN_HEIGHT)
        far = lead_point(FakeAsteroid(x=500.0, y=300.0, vx=4.0),
                         distance=400.0, width=SCREEN_WIDTH,
                         height=SCREEN_HEIGHT)

        # THEN the farther target gets the longer lead (direct proportion
        # to the missile-target distance): 4x the distance -> 4x the lead:
        self.assertAlmostEqual(far[0] - 500.0, 4.0 * (near[0] - 500.0),
                               places=6)

    def test_lead_point_withVerySlowOrVeryNearTarget_shouldApproachZero(self):
        # GIVEN the spec's limit case from either side: zero distance, or
        # zero target speed
        at_muzzle = lead_point(FakeAsteroid(x=500.0, y=300.0, vx=8.0),
                               distance=0.0, width=SCREEN_WIDTH,
                               height=SCREEN_HEIGHT)
        parked = lead_point(FakeAsteroid(x=500.0, y=300.0), distance=400.0,
                            width=SCREEN_WIDTH, height=SCREEN_HEIGHT)

        # THEN both aim points land on the target's own position:
        self.assertEqual((500.0, 300.0), at_muzzle)
        self.assertEqual((500.0, 300.0), parked)

    def test_lead_point_withTargetHeadingOffTheRightEdge_shouldWrapTheAimPointAround(
            self):
        # GIVEN a missile 20 px behind a target on the right edge that is
        # fleeing off-screen at 8 px/frame: lead = 8 * 20 * (1/8) = 20 px
        point = lead_point(FakeAsteroid(x=790.0, y=300.0, vx=8.0),
                           distance=20.0, width=SCREEN_WIDTH,
                           height=SCREEN_HEIGHT)

        # THEN the aim point appears on the LEFT side of the screen - the
        # seam crossing the spec calls for, so the missile steers through
        # the wrap rather than chasing the target around the long way:
        self.assertEqual((10.0, 300.0), point)

    def test_lead_point_withTargetHeadingOffTheBottomEdge_shouldWrapVertically(
            self):
        # GIVEN a target on the bottom edge drifting downward at 8 px/frame
        point = lead_point(FakeAsteroid(x=400.0, y=590.0, vy=8.0),
                           distance=20.0, width=SCREEN_WIDTH,
                           height=SCREEN_HEIGHT)

        # THEN the aim point re-enters from the top edge (same rule, other
        # axis):
        self.assertEqual((400.0, 10.0), point)

    def test_lead_point_withTargetFasterThanTheMissile_shouldCeilingTheLeadAtOneGap(
            self):
        # GIVEN a level-20-class rock running at TWICE the missile's own top
        # speed, 100 px away: the raw spec formula would lead by 200 px -
        # further ahead than the gap the rocket is trying to close
        overdriven = MISSILE_LEAD_MAX_TARGET_SPEED * 2.0
        target = FakeAsteroid(x=500.0, y=300.0, vx=overdriven)

        # WHEN the aim point is computed, THEN it sits exactly ONE GAP (100
        # px) ahead of the rock, ceilinged rather than flung downrange:
        point = lead_point(target, distance=100.0,
                           width=SCREEN_WIDTH, height=SCREEN_HEIGHT)
        self.assertAlmostEqual(100.0, point[0] - 500.0, places=6)
        self.assertAlmostEqual(300.0, point[1], places=6)

    def test_lead_point_withFastDiagonalTarget_shouldKeepTheLeadDirectionUnderTheCeiling(
            self):
        # GIVEN a rock bearing away diagonally (12, -12 - some 17 px/frame)
        # from a missile 50 px off its tail
        target = FakeAsteroid(x=400.0, y=300.0, vx=12.0, vy=-12.0)

        # WHEN the lead is ceilinged, THEN the offset STILL points along the
        # target's velocity (the cap scales the length, never the direction)
        # and measures exactly the one gap it is allowed to lead by:
        point = lead_point(target, distance=50.0,
                           width=SCREEN_WIDTH, height=SCREEN_HEIGHT)
        offset_x = point[0] - 400.0
        offset_y = point[1] - 300.0
        self.assertGreater(offset_x, 0.0)
        self.assertAlmostEqual(50.0, math.hypot(offset_x, offset_y), places=6)
        self.assertAlmostEqual(-offset_x, offset_y, places=6)


class TargetRankingTest(unittest.TestCase):

    def test_rank_targets_by_distance_shouldUseTorusNotRawDistance(self):
        # GIVEN a craft 5 px off the left edge, a rock 5 px off the right
        # (10 px away around the wrap), and one dead center
        craft = FakeCraft(x=5.0, y=300.0)
        across_the_seam = FakeAsteroid(x=795.0, y=300.0)
        mid_field = FakeAsteroid(x=400.0, y=300.0)

        # WHEN they are ranked, THEN the seam rock wins despite losing on raw
        # coordinates:
        ranked = rank_targets_by_distance(
            craft.x, craft.y, [mid_field, across_the_seam],
            SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertEqual([across_the_seam, mid_field], ranked)


# ------------------------------------------------------------ game state tests

class GameStateMissileTest(unittest.TestCase):
    """Locks, impacts, shoot-downs, friendly fire, scoring, and the shared
    thruster loop.

    ``random.random()`` is pinned high so an asteroid impact's powerup/fuel-pod
    rolls can never add drops a test is not about.
    """

    def setUp(self):
        patch = mock.patch.object(game_module.random, "random",
                                  return_value=1.0)
        patch.start()
        self.addCleanup(patch.stop)
        self.app = FakeApp()
        self.state = GameState(self.app)
        self.state._phase = GameState.PHASE_PLAYING
        self.craft_x = self.state._craft.x
        self.craft_y = self.state._craft.y
        self._clear_field()

    # ------------------------------------------------------------- helpers

    def _clear_field(self):
        for name in ("_asteroids", "_ufos", "_missiles", "_projectiles",
                     "_ufo_projectiles", "_mine_projectiles", "_mines",
                     "_wells", "_powerups", "_fuel_pods", "_particles"):
            setattr(self.state, name, [])

    def _give_weapon(self, name, power=1):
        self.state._weapon = make_weapon(name, power)
        return self.state._weapon

    def _missile_at(self, x, y, angle=0.0, vx=0.0, vy=0.0, target=None,
                    grace_frames=MISSILE_SELF_GRACE):
        missile = HomingMissile(x=x, y=y, vx=vx, vy=vy, angle=angle,
                                grace_frames=grace_frames)
        missile.lock_onto(target)
        self.state._missiles.append(missile)
        return missile

    # ------------------------------------------------------------ targeting

    def test_sync_missile_locks_withTwoRocketsAndTwoRocks_shouldLockNearestAndNextNearest(
            self):
        # GIVEN a near rock, a far rock, and two unlocked rockets (a power-3
        # salvo) with the craft between them
        self.state._craft.x, self.state._craft.y = 400.0, 300.0
        near = FakeAsteroid(x=500.0, y=300.0)
        far = FakeAsteroid(x=700.0, y=300.0)
        self.state._asteroids = [far, near]
        first = self._missile_at(400.0, 300.0)
        second = self._missile_at(406.0, 300.0)

        # WHEN locks are handed out, THEN the first rocket gets the nearest
        # rock and the second takes the NEXT nearest rather than sharing:
        self.state._sync_missile_locks(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertIs(near, first.target)
        self.assertIs(far, second.target)

    def test_sync_missile_locks_withOnlyOneRockInPlay_shouldLetBothRocketsShareIt(
            self):
        # GIVEN a single asteroid and two unlocked rockets
        only = FakeAsteroid(x=600.0, y=300.0)
        self.state._asteroids = [only]
        first = self._missile_at(400.0, 300.0)
        second = self._missile_at(406.0, 300.0)

        # WHEN locks are handed out, THEN BOTH are locked on it (spec: two
        # rockets may share the target when there is one object in play):
        self.state._sync_missile_locks(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertIs(only, first.target)
        self.assertIs(only, second.target)

    def test_sync_missile_locks_withUfoCloserThanAnyRock_shouldHuntTheUfo(
            self):
        # GIVEN a saucer nearer the craft than any asteroid
        self.state._asteroids = [FakeAsteroid(x=700.0, y=300.0)]
        ufo = FakeUfo(x=450.0, y=300.0)
        self.state._ufos = [ufo]
        missile = self._missile_at(400.0, 300.0)

        # WHEN locks are handed out, THEN the saucer is the target:
        self.state._sync_missile_locks(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertIs(ufo, missile.target)

    def test_sync_missile_locks_whenItsLockDies_shouldReLockOntoNextNearest(
            self):
        # GIVEN a rocket locked on a rock, with a second rock in play
        doomed = FakeAsteroid(x=500.0, y=300.0)
        survivor = FakeAsteroid(x=600.0, y=300.0)
        self.state._asteroids = [doomed, survivor]
        missile = self._missile_at(400.0, 300.0, target=doomed)

        # WHEN its target leaves play, THEN the next pass re-locks it onto
        # the next nearest hazard instead of leaving it flying blind:
        self.state._asteroids = [survivor]
        self.state._sync_missile_locks(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertIs(survivor, missile.target)

    def test_sync_missile_locks_withNothingToHunt_shouldKeepFlyingStraight(
            self):
        # GIVEN an unlocked rocket and an empty field
        missile = self._missile_at(400.0, 300.0, angle=0.0)

        # WHEN locks are handed out, THEN it stays unlocked rather than
        # erroring, and keeps burning along its current heading:
        self.state._sync_missile_locks(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertIsNone(missile.target)
        before_x = missile.x
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertGreater(missile.x, before_x)

    # -------------------------------------------------------------- impacts

    def test_resolve_missile_hits_withAsteroidImpact_shouldDestroyOutrightAndScoreOneHit(
            self):
        # GIVEN a big (normally splittable) rock and a missile on top of it
        rock = FakeAsteroid(x=400.0, y=300.0, radius=40.0)
        self.state._asteroids = [rock]
        self._missile_at(400.0, 300.0)

        # WHEN impacts resolve, THEN the rock is gone with NO split children
        # and no split() call at all, the missile is gone, and exactly one
        # "Hit" was recorded:
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._asteroids)
        self.assertEqual([], self.state._missiles)
        self.assertEqual(0, rock.split_calls)
        self.assertEqual(1, self.state._score.hits)
        self.assertIn("asteroid_destroyed", self.app.sound.played)

    def test_resolve_missile_hits_withUfoImpact_shouldDestroyBothAndScoreNoHit(
            self):
        # GIVEN a saucer and a missile on top of it
        self.state._ufos = [FakeUfo(x=400.0, y=300.0)]
        self._missile_at(400.0, 300.0)

        # WHEN impacts resolve, THEN both are gone, no hit was counted (the
        # stat counts asteroids only), and the usual UFO cue played:
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._ufos)
        self.assertEqual([], self.state._missiles)
        self.assertEqual(0, self.state._score.hits)
        self.assertIn("ufo_destroyed", self.app.sound.played)

    def test_resolve_missile_hits_withOutOfGracePowerup_shouldDestroyBothWithoutScore(
            self):
        # GIVEN a grace-expired powerup icon in a missile's path
        self.state._powerups = [FakePowerup(400.0, 300.0, in_grace=False)]
        self._missile_at(400.0, 300.0)

        # WHEN impacts resolve, THEN the icon and the missile are both gone
        # and nothing scored:
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._powerups)
        self.assertEqual([], self.state._missiles)
        self.assertEqual(0, self.state._score.hits)

    def test_resolve_missile_hits_withInGracePowerup_shouldLeaveThemBothAlone(
            self):
        # GIVEN a freshly spawned (grace-protected) icon in the path
        self.state._powerups = [FakePowerup(400.0, 300.0, in_grace=True)]
        missile = self._missile_at(400.0, 300.0)

        # WHEN impacts resolve, THEN the icon survives and so does the
        # missile: grace is immunity, not an invitation to score:
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual(1, len(self.state._powerups))
        self.assertEqual([missile], self.state._missiles)

    def test_resolve_missile_hits_withTwoRocketsOnTopOfEachOther_shouldKeepThemBoth(
            self):
        # GIVEN two coincident missiles and nothing else to hit
        first = self._missile_at(400.0, 300.0)
        second = self._missile_at(400.0, 300.0, angle=180.0)

        # WHEN impacts resolve, THEN neither engages the other (spec: they
        # pass through each other):
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([first, second], self.state._missiles)

    # -------------------------------------------------------- friendly fire

    def test_resolve_missile_hits_afterGraceOnCraftContact_shouldEndGameWithFriendlyFire(
            self):
        # GIVEN a missile past its launch grace, sitting on the craft
        self._missile_at(self.craft_x, self.craft_y, grace_frames=0)

        # WHEN impacts resolve, THEN the frame aborts on the plain "FRIENDLY
        # FIRE!" message:
        self.assertFalse(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual(FRIENDLY_FIRE_MESSAGE, self.app.game_over_message)

    def test_resolve_missile_hits_withinLaunchGrace_shouldNotTouchTheCraft(
            self):
        # GIVEN a missile inside its 30-frame grace, on top of the ship
        self._missile_at(self.craft_x, self.craft_y)

        # WHEN impacts resolve, THEN the game continues:
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual("NOT CALLED", self.app.game_over_message)

    def test_resolve_missile_hits_atPower5_shouldPassThroughTheCraftHarmlessly(
            self):
        # GIVEN a power-5 missile weapon and its own grace-expired missile on
        # top of the ship
        self._give_weapon(MISSILE_WEAPON_NAME, power=5)
        self._missile_at(self.craft_x, self.craft_y, grace_frames=0)

        # WHEN impacts resolve, THEN the owner is immune: no game over, and
        # the rocket lives to hunt:
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual("NOT CALLED", self.app.game_over_message)
        self.assertEqual(1, len(self.state._missiles))

    def test_resolve_missile_hits_atPower4_shouldStillKillItsOwnShip(self):
        # GIVEN the same setup one power level lower (the perk is level 5's)
        self._give_weapon(MISSILE_WEAPON_NAME, power=4)
        self._missile_at(self.craft_x, self.craft_y, grace_frames=0)

        # WHEN impacts resolve, THEN it is still friendly fire:
        self.assertFalse(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))

    def test_resolve_missile_hits_withShieldRaised_shouldShootRocketDownWithNoBounce(
            self):
        # GIVEN the ramming shield raised and a grace-expired missile inside
        # the ring (but not on the ship itself)
        shield = self._give_weapon("Shield", power=1)
        shield.firing = True
        self._missile_at(self.craft_x + 30.0, self.craft_y, grace_frames=0)

        # WHEN impacts resolve, THEN the missile is destroyed, the ship took
        # no bounce, and nothing died:
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._missiles)
        self.assertEqual((0.0, 0.0),
                         (self.state._craft.vx, self.state._craft.vy))
        self.assertEqual("NOT CALLED", self.app.game_over_message)

    # ---------------------------------------------------------- shoot-downs

    def test_resolve_projectile_hits_withCannonShotOnMissile_shouldDestroyBothAndScoreNothing(
            self):
        # GIVEN a cannon projectile on top of one of the player's own missiles
        self._give_weapon("Cannon", power=1)
        self.state._projectiles = [CannonProjectile(x=400.0, y=300.0,
                                                    vx=0.0, vy=0.0)]
        self._missile_at(400.0, 300.0)

        # WHEN projectile hits resolve, THEN both are gone and nothing scored
        # (the player destroying their own missile is not a "Hit"):
        self.assertTrue(self.state._resolve_projectile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._projectiles)
        self.assertEqual([], self.state._missiles)
        self.assertEqual(0, self.state._score.hits)

    def test_resolve_laser_hits_withBeamOnMissile_shouldDestroyRocketAndSpendBeam(
            self):
        # GIVEN a firing level-1 laser aimed straight down a missile
        laser = self._give_weapon("Laser", power=1)
        laser.firing = True
        self.state._craft.x, self.state._craft.y = 400.0, 300.0
        self.state._craft.angle = 0.0
        self._missile_at(430.0, 300.0)

        # WHEN the beam is resolved, THEN the rocket is gone and the beam was
        # deactivated by the hit:
        self.state._resolve_laser_hits(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertEqual([], self.state._missiles)
        self.assertFalse(laser.firing)

    def test_resolve_ufo_projectile_hits_withHostileShotOnMissile_shouldDestroyBoth(
            self):
        # GIVEN a UFO bullet on top of a missile
        self.state._ufo_projectiles = [CannonProjectile(x=400.0, y=300.0,
                                                        vx=0.0, vy=0.0)]
        self._missile_at(400.0, 300.0)

        # WHEN hostile shots resolve, THEN the missile is shot down and the
        # bullet is consumed with it:
        self.assertTrue(self.state._resolve_ufo_projectile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._missiles)
        self.assertEqual([], self.state._ufo_projectiles)

    def test_resolve_mine_interactions_withMissileContact_shouldDetonateMineAndDestroyRocket(
            self):
        # GIVEN an armed mine and a missile on top of it
        self.state._mines = [ShrapnelMine(x=400.0, y=300.0, vx=0.0, vy=0.0,
                                         power_level=1)]
        self._missile_at(400.0, 300.0)

        # WHEN mine interactions resolve, THEN the mine is gone, its 8-way
        # burst is live, and the missile went with it:
        self.assertTrue(self.state._resolve_mine_interactions(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._mines)
        self.assertEqual([], self.state._missiles)
        self.assertEqual(8, len(self.state._mine_projectiles))

    def test_resolve_mine_projectile_hits_withShrapnelOnMissile_shouldDestroyBoth(
            self):
        # GIVEN a mine burst shot on top of a missile
        self.state._mine_projectiles = [CannonProjectile(x=400.0, y=300.0,
                                                         vx=0.0, vy=0.0)]
        self._missile_at(400.0, 300.0)

        # WHEN shrapnel resolves, THEN both are gone:
        self.assertTrue(self.state._resolve_mine_projectile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._missiles)
        self.assertEqual([], self.state._mine_projectiles)

    def test_resolve_gravity_well_contacts_withRocketOnCore_shouldShootItDownAndLeaveTheWell(
            self):
        # GIVEN a live well, far from the craft, with a missile sitting on its
        # crush core
        well = GravityWell(x=700.0, y=100.0, power_level=1)
        self.state._wells = [well]
        self._missile_at(700.0, 100.0)

        # WHEN well contacts resolve, THEN the missile is gone and the well is
        # entirely unaffected (still live, still its own length):
        self.assertTrue(self.state._resolve_gravity_well_contacts(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._missiles)
        self.assertEqual([well], self.state._wells)

    def test_apply_gravity_well_pull_shouldDragMissilesTowardTheCore(self):
        # GIVEN a well 100 px off a parked missile's nose (inside its field)
        self.state._wells = [GravityWell(x=500.0, y=300.0, power_level=1)]
        missile = self._missile_at(400.0, 300.0)

        # WHEN the field acts, THEN the missile gains velocity toward the
        # core: it is explicitly NOT pull-immune:
        self.state._apply_gravity_well_pull(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertGreater(missile.vx, 0.0)

    # -------------------------------------- launching through the game state

    def test_on_weapon_press_withPower3Salvo_shouldRecordOneShotAndOneSound(
            self):
        # GIVEN a power-3 missile weapon, ready to fire
        self._give_weapon(MISSILE_WEAPON_NAME, power=3)

        # WHEN fire is pressed once, THEN two rockets are in play but exactly
        # ONE shot was recorded and ONE launch cue played:
        self.state._on_weapon_press()
        self.assertEqual(2, len(self.state._missiles))
        self.assertEqual(1, self.state._score.shots_fired)
        self.assertEqual([SFX_MISSILE_LAUNCH], self.app.sound.played)

    def test_on_weapon_press_duringReload_shouldRecordNoShotAndNoSound(self):
        # GIVEN a power-1 missile weapon that has already fired
        self._give_weapon(MISSILE_WEAPON_NAME, power=1)
        self.state._on_weapon_press()

        # WHEN the bar is hammered on the very next frame, THEN no second
        # shot and no second cue appear:
        self.state._on_weapon_press()
        self.assertEqual(1, self.state._score.shots_fired)
        self.assertEqual([SFX_MISSILE_LAUNCH], self.app.sound.played)

    def test_update_withAFieldToHunt_shouldLockAndMoveItsMissiles(self):
        # GIVEN one rock and one fresh, unlocked missile
        rock = FakeAsteroid(x=600.0, y=300.0)
        self.state._asteroids = [rock]
        missile = self._missile_at(self.craft_x, self.craft_y)
        before = (missile.x, missile.y)

        # WHEN a frame runs, THEN the missile has been given its lock and has
        # moved under its own power:
        self.state.update()
        self.assertIs(rock, missile.target)
        self.assertNotEqual(before, (missile.x, missile.y))

    # ------------------------------------------------------------ fuel limit

    def test_update_withOnlyAFuelExhaustedMissileInPlay_shouldStopTheThrusterLoop(
            self):
        # GIVEN a field, a craft that is NOT thrusting, and a missile whose
        # tank is already empty (it coasts; it does not burn)
        self.state._asteroids = [FakeAsteroid(600.0, 300.0)]
        missile = self._missile_at(400.0, 100.0)
        missile.fuel = 0

        # WHEN a frame runs with no keys held, THEN nothing is burning, so
        # the shared thruster loop is dropped (the loop follows the BURNING,
        # not the presence - spec implementation note):
        self.state.update()
        self.assertNotIn(SFX_THRUSTERS, self.app.sound.active_loops)

    def test_update_withFuelExhaustedMissileButThrustingCraft_shouldKeepTheThrusterLoop(
            self):
        # GIVEN the same spent missile and a craft that IS thrusting
        self.state._asteroids = [FakeAsteroid(600.0, 300.0)]
        missile = self._missile_at(400.0, 100.0)
        missile.fuel = 0
        self.state._held_keys.add(pygame.K_UP)

        # WHEN a frame runs, THEN the craft's own burn keeps the shared loop
        # alive (the spec's EITHER leg):
        self.state.update()
        self.assertIn(SFX_THRUSTERS, self.app.sound.active_loops)

    def test_on_weapon_press_shouldNotTouchTheCraftsFuelTank(self):
        # GIVEN a missile weapon ready to fire and a craft that has already
        # spent most of its tank
        self._give_weapon(MISSILE_WEAPON_NAME, power=1)
        self.state._craft.fuel = 123

        # WHEN a rocket launches, THEN the craft's tank is untouched - the
        # missile's fuel is its own independent supply (spec: Fuel limit):
        self.state._on_weapon_press()
        self.assertEqual(123, self.state._craft.fuel)
        self.assertEqual(1, len(self.state._missiles))
        self.assertEqual(MISSILE_FUEL_MAX, self.state._missiles[0].fuel)

    # ------------------------------------------------------------- armament

    def test_resolve_missile_hits_withFuelExhaustedMissileOnAsteroid_shouldStillDetonate(
            self):
        # GIVEN a spent (fuel-depleted, parked) missile sitting on a big
        # rock: the warhead is still armed even with an empty tank
        rock = FakeAsteroid(x=400.0, y=300.0, radius=40.0)
        self.state._asteroids = [rock]
        missile = self._missile_at(400.0, 300.0)
        missile.fuel = 0

        # WHEN impacts resolve, THEN the usual rules apply unchanged: the
        # rock is destroyed outright (no split), the missile goes with it,
        # and the "Hit" scores:
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._asteroids)
        self.assertEqual([], self.state._missiles)
        self.assertEqual(0, rock.split_calls)
        self.assertEqual(1, self.state._score.hits)

    def test_resolve_missile_hits_withFuelExhaustedMissileOnTheCraft_shouldStillBeFriendlyFire(
            self):
        # GIVEN a spent missile past its launch grace, sitting on the craft
        # (below power 5 the craft is NOT on the "other than" list)
        missile = self._missile_at(self.craft_x, self.craft_y,
                                   grace_frames=0)
        missile.fuel = 0

        # WHEN impacts resolve, THEN it is still an immediate FRIENDLY
        # FIRE! game over:
        self.assertFalse(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual(FRIENDLY_FIRE_MESSAGE, self.app.game_over_message)

    def test_resolve_missile_hits_withFuelExhaustedMissileAtPower5_shouldPassThroughTheCraft(
            self):
        # GIVEN the same setup with the power-5 missile weapon (the spec
        # exception: the craft IS on the "other than" list at level 5)
        self._give_weapon(MISSILE_WEAPON_NAME, power=5)
        missile = self._missile_at(self.craft_x, self.craft_y,
                                   grace_frames=0)
        missile.fuel = 0

        # WHEN impacts resolve, THEN the spent rocket passes through the
        # ship harmlessly and stays in play:
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual("NOT CALLED", self.app.game_over_message)
        self.assertEqual([missile], self.state._missiles)

    def test_resolve_missile_hits_withFuelExhaustedMissileOnAFuelPod_shouldDetonateBothWithoutRefueling(
            self):
        # GIVEN a spent missile touching an out-of-grace fuel pod
        self.state._fuel_pods = [FakePowerup(400.0, 300.0, in_grace=False)]
        missile = self._missile_at(400.0, 300.0)
        missile.fuel = 0

        # WHEN impacts resolve, THEN the spec's "the missile does not
        # refuel from the fuel pod" holds: the usual collision rules apply -
        # pod destroyed, missile detonated with it, no second chance:
        self.assertTrue(self.state._resolve_missile_hits(
            SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual([], self.state._fuel_pods)
        self.assertEqual([], self.state._missiles)

    # ------------------------------------------------------------------ audio

    def test_update_withOnlyMissilesBurning_shouldKeepTheThrusterLoopRunning(
            self):
        # GIVEN a field, a craft that is NOT thrusting, and one burning
        # missile (its tank still has fuel in it)
        self.state._asteroids = [FakeAsteroid(600.0, 300.0)]
        missile = self._missile_at(400.0, 100.0)
        missile.update(SCREEN_WIDTH, SCREEN_HEIGHT)

        # WHEN a frame runs with no keys held, THEN the shared thruster loop
        # is still wanted (the spec's EITHER/OR rule):
        self.state.update()
        self.assertIn(SFX_THRUSTERS, self.app.sound.active_loops)

    def test_update_withNothingBurning_shouldStopTheThrusterLoop(self):
        # GIVEN a field and no missiles, no thrust, no UFOs
        self.state._asteroids = [FakeAsteroid(600.0, 300.0)]

        # WHEN a frame runs, THEN nothing wants the thruster loop:
        self.state.update()
        self.assertNotIn(SFX_THRUSTERS, self.app.sound.active_loops)

    # -------------------------------------------------------------- lifecycle

    def test_advance_level_shouldRemoveEveryHomingMissileFromPlay(self):
        # GIVEN missiles in play and a rock left to clear the frame
        self._missile_at(400.0, 300.0)
        self.state._asteroids = [FakeAsteroid(100.0, 100.0)]

        # WHEN the level advances, THEN every missile left with the level:
        self.state._advance_level()
        self.assertEqual([], self.state._missiles)

    def test_debug_hotkey_h_shouldSpawnADodgerBlueHomingMissileIcon(self):
        # GIVEN a debug-mode game in the playing phase
        # WHEN the H hotkey lands, THEN a missile icon spawns in the spec's
        # dodger blue with the spec's "H" letter:
        self.state._handle_debug_key(pygame.K_h)
        self.assertEqual(1, len(self.state._powerups))
        self.assertEqual(MISSILE_WEAPON_NAME, self.state._powerups[0].weapon_name)
        self.assertEqual(DODGER_BLUE, self.state._powerups[0].fill)
        self.assertEqual("H", POWERUP_LETTERS[MISSILE_WEAPON_NAME])

    def test_collect_drops_withMissileIcon_shouldSwitchToMissilesAtPower1(
            self):
        # GIVEN a power-3 cannon-armed craft and a missile icon on top of it
        self._give_weapon("Cannon", power=3)
        self.state._powerups = [Powerup(self.craft_x, self.craft_y,
                                       MISSILE_WEAPON_NAME)]

        # WHEN drops are collected, THEN the ship carries a POWER-1 missile
        # weapon (a different type switches at power 1) drawn in dodger blue:
        self.state._collect_drops(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.assertIsInstance(self.state._weapon, HomingMissiles)
        self.assertEqual(1, self.state._weapon.power())
        self.assertEqual(DODGER_BLUE, self.state._weapon.LABEL_COLOR)

    def test_hud_data_withMissileWeapon_shouldReportItInDodgerBlue(self):
        # GIVEN a power-2 missile weapon in play
        self._give_weapon(MISSILE_WEAPON_NAME, power=2)

        # WHEN the HUD reads the frame, THEN the weapon line carries the new
        # name and color (no charge bar - a missile weapon has none):
        data = self.state._hud_data()
        self.assertEqual(MISSILE_WEAPON_NAME, data.weapon_name)
        self.assertEqual(DODGER_BLUE, data.weapon_color)
        self.assertEqual(2, data.power_level)
        self.assertIsNone(data.charge_fraction)


if __name__ == "__main__":
    unittest.main()
