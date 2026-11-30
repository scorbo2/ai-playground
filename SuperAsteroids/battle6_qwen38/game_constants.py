"""Global constants for SuperAsteroids.

Per the project plan (see SuperAsteroids2.md), all tunable game parameters
live here so game mechanics can be adjusted in one place instead of
searching across state and entity modules.
"""

# ------------------------------------------------------------------ framerate
FPS = 60                                       # spec: frame rate locked at 60 FPS
TEST_MODE_DURATION_SECONDS = 0.250             # --test exits after 250 ms

# ------------------------------------------------------------------ audio
# Mixer pre_init configuration, applied before pygame.init() so the mixer
# setup is visible in one place. The values match both the shipped WAV
# format (44.1 kHz, 16-bit) and pygame's own defaults, so this is
# documentation of the config rather than a workaround.
SFX_SAMPLE_RATE = 44100
SFX_SAMPLE_SIZE = -16                          # signed 16-bit
SFX_MIXER_CHANNELS = 2    # stereo (1=mono); NOT the number of simultaneous voices
SFX_MIXER_BUFFER = 512

# -------------------------------------------------------------------- window
INITIAL_WINDOW_SIZE = (800, 600)
MIN_WINDOW_WIDTH = 400                         # resizes below this are rejected
MIN_WINDOW_HEIGHT = 300

# -------------------------------------------------------------------- colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
YELLOW = (255, 255, 0)
ORANGE = (255, 165, 0)
BROWN = (139, 69, 19)
LIGHT_BLUE = (173, 216, 230)
DODGER_BLUE = (30, 144, 255)             # homing missile HUD + powerup icon
CYAN = (0, 255, 255)
MAGENTA = (255, 0, 255)
LIGHT_RED = (255, 127, 127)
LIGHT_GRAY = (200, 200, 200)
DARK_GRAY = (64, 64, 64)
GRAY = (128, 128, 128)
ASTEROID_MIN_FILL = 72                         # 72,72,72  (random asteroid fills)
ASTEROID_MAX_FILL = 152                        # 152,152,152
FUEL_BAR_FG = (0, 255, 0)                      # bright green (same value as
                                               # GREEN; named per the spec's
                                               # suggested constants)
FUEL_BAR_BG = (0, 64, 0)                       # dark green

# --------------------------------------------------------------------- fonts
# Pixel sizes for pygame's built-in font.
TITLE_FONT_SIZE = 96                           # "SuperAsteroids" on the title screen
HEADING_FONT_SIZE = 48                         # mode headings (GAME MODE / PAUSE / GAME OVER)
BODY_FONT_SIZE = 22                            # control instructions, on-screen hints

# ------------------------------------------------------------ title screen text
GAME_TITLE = "SuperAsteroids"
TITLE_SCREEN_CONTROL_LINES = (
    "Left/Right: rotate  |  Up: thrust  |  Space: weapon",
    "F11: full screen  |  F2: sound on/off",
    "ESC: exit",
)
TITLE_SCREEN_START_PROMPT = "Press Enter to start"

# ------------------------------------------------------------------ asteroids
# Per-level spawn rules. Speed range is a pure function of the level number,
# but the COUNT is not: it grows by a random 1-2 on each level advancement,
# so the owning game state tracks the current count and passes it in
# (Stage 4 wires up the advancement trigger itself).
LEVEL_1_ASTEROID_COUNT = 5
LEVEL_ASTEROID_COUNT_INCREMENT = (1, 2)        # random, per level advancement
ASTEROID_LARGEST_RADIUS = 40                   # level-start asteroids
ASTEROID_MIN_SPEED = 1.5                       # px/frame, level 1 lower bound
ASTEROID_MAX_SPEED = 2.5                       # px/frame, level 1 upper bound
ASTEROID_SPEED_INCREMENT_PER_LEVEL = 0.3       # added to both bounds, no cap
# Spawn clearance shared by EVERY spawn rule that must keep away from the
# craft (level asteroids, --debug powerups): never closer than this.
CRAFT_SPAWN_SAFE_DISTANCE = 200            # px; never spawn closer than this
ASTEROID_SPAWN_ATTEMPTS = 50                   # random tries before a corner
# Tumbling. Rotates inversely with size: radius >= LARGE is 1 deg/frame,
# radius <= SMALL is 10 deg/frame, linearly interpolated between the anchors.
ASTEROID_ROTATION_RADIUS_LARGE = 40
ASTEROID_ROTATION_RATE_LARGE = 1.0             # degrees/frame
ASTEROID_ROTATION_RADIUS_SMALL = 20
ASTEROID_ROTATION_RATE_SMALL = 10.0            # degrees/frame
# Weapon impact -> split rules (stages 4-6 trigger these). Radius below the
# split threshold is destroyed outright instead of splitting further.
ASTEROID_MIN_RADIUS_FOR_SPLIT = 20
ASTEROID_SPLIT_CHILDREN = (2, 3)               # random per impact
ASTEROID_SPLIT_RADIUS_DIVISOR = 1.5
ASTEROID_SPLIT_SPEED_MULTIPLIER = 1.2
# Irregular outline, per the spec's suggested generation.
ASTEROID_VERTEX_COUNT_RANGE = (8, 14)
ASTEROID_VERTEX_RADIUS_FACTOR_RANGE = (0.75, 1.25)
ASTEROID_OUTLINE_WIDTH = 2

# ------------------------------------------------------------- title screen
# Cosmetic asteroids: same movement, tumbling, and wrapping as game asteroids.
TITLE_ASTEROID_COUNT_RANGE = (3, 6)

# ---------------------------------------------------------------- player craft
# The craft is an elongated triangle, 20 px wide (base) by 30 px tall
# (apex to base), drawn with a white outline and light gray fill.
PLAYER_SHAPE_WIDTH = 20
PLAYER_SHAPE_HEIGHT = 30
PLAYER_OUTLINE_WIDTH = 2
# Bounding circle for ALL collision checks, and the wrap margin (spec:
# "Collision detection" -> "Player craft: a simple 20px radius circle").
PLAYER_RADIUS = 20
# Screen-angle convention (degrees): 0 = +X axis, positive toward +Y
# (screen coordinates). "Up" is therefore -90, the craft's start heading.
PLAYER_START_ANGLE = -90.0
PLAYER_ROTATION_SPEED = 5.0            # degrees/frame while left/right held
PLAYER_ACCELERATION = 0.3              # px/frame^2 in facing dir while Up held
PLAYER_MAX_SPEED = 8.0                 # px/frame, clamped after thrust
PLAYER_FRICTION = 0.98                 # velocity multiplier/frame when not thrusting
PLAYER_STALL_SPEED = 0.05              # px/frame; below this, speed snaps to 0

# ------------------------------------------------------------- weapon system
# Shared by the charged weapons (Laser + Ramming Shield): 100 units of
# charge, activation blocked below 20, power levels capped at 4.
WEAPON_CHARGE_MAX = 100
WEAPON_MIN_ACTIVATE_CHARGE = 20
MAX_WEAPON_POWER = 5

# --------------------------------------------------------------------- cannon
CANNON_PROJECTILE_SIZE = 2             # px: projectiles are 2x2 square blocks
CANNON_PROJECTILE_SPEED = 6            # px/frame added to craft velocity
CANNON_PROJECTILE_DISTANCE = 1000      # px cumulative travel before expiring
                                        # (wraps are transparent to this counter)
CANNON_MAX_PROJECTILES_L1 = 3          # in-flight cap at power level 1
CANNON_PROJECTILE_SIZE_L3 = 4          # px: level 3 projectiles are 4x4 blocks
CANNON_PROJECTILE_SPEED_L3 = 8         # px/frame (levels 1-2 stay at 6)
CANNON_PROJECTILE_SIZE_L4 = 6          # px: level 4 projectiles are 6x6 blocks (+2 from L3)
CANNON_PROJECTILE_SPEED_L4 = 10        # px/frame (+2 from L3)
CANNON_PROJECTILE_SIZE_L5 = 8          # px: level 5 projectiles are 8x8 blocks (+2 from L4)
CANNON_ARC_DEGREES_L2 = 20             # the 3-shot fan, levels 2 and 3
CANNON_MAX_PROJECTILES_L2 = 9          # in-flight cap at power level 2
# One row per power level (index = power_level - 1):
# (shots per press, arc degrees, projectile size, speed, color, in-flight cap).
# cap None = unlimited (level 3). A press is blocked when in_flight +
# shots_per_press would exceed the cap - which reproduces the spec's level 1
# rule ("cap of 3") and level 2 rule ("more than 6 in flight -> nothing").
CANNON_LEVEL_SPECS = (
    (1, 0, CANNON_PROJECTILE_SIZE, CANNON_PROJECTILE_SPEED, YELLOW,
     CANNON_MAX_PROJECTILES_L1),
    (3, CANNON_ARC_DEGREES_L2, CANNON_PROJECTILE_SIZE, CANNON_PROJECTILE_SPEED,
     ORANGE, CANNON_MAX_PROJECTILES_L2),
    (3, CANNON_ARC_DEGREES_L2, CANNON_PROJECTILE_SIZE_L3,
     CANNON_PROJECTILE_SPEED_L3, WHITE, None),
    (3, CANNON_ARC_DEGREES_L2, CANNON_PROJECTILE_SIZE_L4,
     CANNON_PROJECTILE_SPEED_L4, CYAN, None),
    (3, CANNON_ARC_DEGREES_L2, CANNON_PROJECTILE_SIZE_L5,
     CANNON_PROJECTILE_SPEED_L4, ORANGE, None),
)
CANNON_SELF_GRACE = 30                 # frames a projectile cannot hit its own craft
FRIENDLY_FIRE_MESSAGE = "FRIENDLY FIRE!"

# -------------------------------------------------------------------- laser
# One tuple per power level (index = power_level - 1). Level 3 keeps level 2's
# drain/recharge rates and goes white (the beam color is derived in Laser).
# Level 4 extends the beam to 200 px; level 5 extends to 250 px and turns orange.
LASER_WIDTHS = (1, 2, 3, 4, 5)         # px
LASER_LENGTHS = (100, 125, 150, 200, 250)  # px, from the craft's tip
LASER_DRAIN = (3, 2, 2, 2, 2)          # charge units/frame while the key is held
LASER_RECHARGE = (1, 2, 2, 2, 2)       # charge units/frame once released
LASER_SAMPLE_STEP = 2                  # px per collision sample (spec suggestion)

# ------------------------------------------------------------------- shield
# Level 4: radius 50 px (+10 from L3), drain 2 units/frame (-1 from L3).
# Level 5: radius 60 px (+10 from L4), turns orange; other stats unchanged.
SHIELD_RADII = (35, 35, 40, 50, 100)    # px around the craft
SHIELD_BORDER_WIDTHS = (1, 2, 4, 5, 10) # px
SHIELD_DRAIN = (5, 3, 3, 2, 2)         # charge units/frame while the key is held
SHIELD_RECHARGE = (1, 3, 3, 3, 3)      # charge units/frame once released
# Ramming bounce speed = impacting radius / divisor (spec: 40 px rock at
# level 1 -> 40/5 = 8 px/frame, the craft's max speed).
SHIELD_BOUNCE_DIVISORS = (5, 8, 10, 10, 10)

# ----------------------------------------------------------------- shrapnel mines
# A mine is dropped from the craft's rear, coasts to a stop under the craft's
# friction, and - once its launch grace expires - arms when something comes
# within its invisible activation radius. A mine that is touched outright (or
# whose arming countdown runs out) detonates into an 8-way burst of cannon
# projectiles. Per the spec, mines and their projectiles wrap the screen, and
# undetonated mines leave play at the end of each level.
MINE_RADIUS = 12                       # drawn circle = collision radius (spec)
MINE_OUTLINE_WIDTH = 2                 # white border
MINE_FILL = BROWN                      # brown fill
# The "crosshair" inside the circle pulses YELLOW for a few frames on a
# fixed cadence. Its steady color is light gray while the mine is armed but
# not yet activated, and light red once activated (the pulse itself stays).
MINE_CROSSHAIR_IDLE = (170, 170, 170)  # light gray, unactivated
MINE_CROSSHAIR_ACTIVE = LIGHT_RED      # light red, activated
MINE_CROSSHAIR_PULSE_INTERVAL = 120    # frames between pulses
MINE_CROSSHAIR_PULSE_YELLOWS = 5       # frames yellow during each pulse
# Launch: the craft's velocity plus this much BACKWARD drift (spec: 2 px/frame).
MINE_BACK_LAUNCH_SPEED = 2
# Invisible activation radius: ANY object entering it (once out of grace)
# arms the mine and starts the detonation countdown. Wrap-aware (spec).
MINE_ACTIVATION_RADIUS = 150
MINE_GRACE = 90                        # frames with no activation (all objects)
                                       # and no self-collision (craft only)
MINE_DETONATION_DELAY = 60             # frames from activation to explosion
# Detonation: an outward burst of cannon-style projectiles (N,NE,E,SE,S,SW,W,
# NW) plus a 100-particle brown explosion (same count as a UFO, spec).
MINE_BURST_ANGLE_STEP = 45             # 8 compass points, 45 deg apart
MINE_BURST_ANGLES = tuple(a * MINE_BURST_ANGLE_STEP for a in range(8))
MINE_BURST_PROJECTILE_DISTANCE = 500   # shorter than the player's 1000 px
MINE_DETONATION_PARTICLE_COUNT = 100   # same as the UFO explosion
MINE_DETONATION_COLOR = BROWN
# One row per power level (index = power_level - 1):
#   (in-play cap, burst projectile size, burst projectile speed, its color).
# Levels 1 and 2 burst level-1 cannon shots (2x2 yellow at 6 px/frame); level
# 3 bumps the burst to level-3 cannon shots (4x4 white at 8 px/frame). All
# burst shots travel MINE_BURST_PROJECTILE_DISTANCE and carry no grace.
MINE_LEVEL_SPECS = (
    (1, CANNON_PROJECTILE_SIZE, CANNON_PROJECTILE_SPEED, YELLOW),
    (3, CANNON_PROJECTILE_SIZE, CANNON_PROJECTILE_SPEED, YELLOW),
    (5, CANNON_PROJECTILE_SIZE_L3, CANNON_PROJECTILE_SPEED_L3, WHITE),
    (None, CANNON_PROJECTILE_SIZE_L4, CANNON_PROJECTILE_SPEED_L4, CYAN),
    # Level 5: no cap, same burst as L4, player is immune to own mine projectiles.
    (None, CANNON_PROJECTILE_SIZE_L4, CANNON_PROJECTILE_SPEED_L4, CYAN),
)
MINE_FRIENDLY_FIRE_MESSAGE = "FRIENDLY FIRE - WATCH THOSE MINES!"

# ------------------------------------------------------------- gravity wells
# The fifth weapon. Where the other four each put a thing BETWEEN the craft
# and the world (a projectile, a beam, a ring, a bomb), a gravity well puts a
# region of CURVED SPACE in the world: each PRESS anchors a singularity a
# fixed distance astern of the craft's tail, it drags every hazard inside its
# pull radius toward a crush core, and it consumes whatever reaches the core.
# It fires on press (not charge), its in-play count is capped per power level
# exactly like the mine weapon, and every number that matters lives in
# GRAVITY_WELL_LEVEL_SPECS below.
#
# Contracts worth knowing before tuning anything here:
#   - the well is WORLD-ANCHORED: the craft's heading only chooses where it
#     lands. The well then holds that spot for its whole lifetime, so it is
#     area denial, not a missile. It has no velocity of its own and is not
#     affected by other wells;
#   - it pulls ASTEROIDS, UFOs, MINES and the CRAFT. Projectiles are exempt
#     (bending one would lie about its cumulative travel budget - the spec
#     counts pixels flown), and powerup icons / fuel pods are exempt (a
#     pickup that gets flung around turns collection into luck);
#   - the crush core consumes what touches it: asteroids are destroyed
#     OUTRIGHT (no split - a well is a grinder, not a mulcher), UFOs die,
#     mines detonate (so a well is a chain-reaction trigger), and the craft
#     dies unless the ramming shield is raised or the player's own weapon is
#     a power-5 well (the L5 perk: the singularity knows its owner);
#   - when a well expires it COLLAPSES: an inward-bursting particle flash and
#     an outward eviction kick on everything still inside the field. The kick
#     is always away from the core, so it never kills - it clears the board.
# Deployed 200 px past the TAIL (215 px from the craft's center), not
# point-blank. Aft, not ahead, so the deployment reads like a mine drop: you
# lay the well and the very next thrust carries you out of it. The bearing is
# cosmetic to the physics - the well is world-anchored and the stand-off from
# the craft's center is the same 215 px either way. That stand-off is a
# difficulty ramp, not a safety net: levels 1-3 (fields of 120/150/180 px)
# cannot reach the caster at all, level 4's 220 px field reaches back and eats
# a parked ship in about a second, and level 5's caster is exempt by the perk.
# The distance is also a deliberate margin against the craft's 8 px/frame top
# speed - sailing back onto your own core should be a decision (a third of a
# second of visible black hole approaching, and it now arrives from BEHIND you,
# off the stern), never an accident of thrusting forward while the fire button
# is held.
GRAVITY_WELL_LAUNCH_DISTANCE = 200     # px astern of the craft's tail
# The pull strength actually applied to the craft is scaled down by this:
# the player should feel dragged, not helplessly vacuumed. Deliberately NOT
# zero - a well you can stand on with impunity is a free asteroid vacuum, and
# the slingshot/orbit play the drag enables is half the weapon's identity.
GRAVITY_WELL_CRAFT_PULL_FACTOR = 0.5
# ...and the craft's pull is FLOORED by this. The floor is not cosmetic: the
# craft applies friction BEFORE integrating its position, and its stall rule
# (PLAYER_STALL_SPEED) snaps anything under 0.05 px/frame to zero. A pull
# weaker than that threshold leaves the player craft not slightly dragged but
# COMPLETELY unmoved - a well that is secretly inert. The floor keeps the
# hazard (and the slingshot) honest at every power level; against the 0.98
# friction it settles at ~3 px/frame of drift, versus the craft's 0.3
# px/frame^2 thrust, so fighting out of it is easy if you notice in time.
GRAVITY_WELL_MIN_CRAFT_PULL = 0.06
# Mines coast under the same friction + stall rules as the craft, so the table
# strengths below are all kept above that 0.05 threshold too (see
# GRAVITY_WELL_STRENGTH_MIN) - otherwise a level-1 field would bend asteroids
# beautifully while leaving mines glued to the floor.
GRAVITY_WELL_STRENGTH_MIN = 0.06
# Popped wells fling everything still inside the field outward, linearly
# fading to nothing at the rim. px/frame at the core.
GRAVITY_WELL_COLLAPSE_KICK = 2.0
# Pulled objects are speed-clamped: a level-5 well would otherwise accelerate
# a rock to absurd speeds over its 600-frame lifetime (and an over-fast rock
# tunnels straight through the core without ever being eaten).
GRAVITY_WELL_MAX_PULLED_SPEED = 9.0
# Power level at which the player's own wells stop pulling / crushing them.
GRAVITY_WELL_SELF_IMMUNE_POWER = 5
# One row per power level (index = power_level - 1):
#   (in-play cap, pull radius, pull strength px/frame^2, crush core radius,
#    lifetime frames, color). Cap None = unlimited. A press at the cap is
#    BLOCKED - not a successful activation, so it scores no shot and plays no
#    SFX (same contract as the mine weapon).
# L1 is a small eddy that merely nudges a nearby rock off course; L5 is the
# deliberately overpowered one: unlimited 300 px maelstroms that eat the whole
# field, and they no longer reach the player who cast them. Every strength also
# clears GRAVITY_WELL_STRENGTH_MIN (the friction/stall caveat above), and with
# the launch stand-off (215 px) only the level-4 field reaches back to the
# caster - the self-hazard arrives exactly where the weapon gets big. The aft
# anchor does not change that reach-back (the stand-off is identical either
# way); it changes the escape, since the ship now starts inside the rim and
# walks OUT of it under normal forward thrust instead of thrusting deeper in.
GRAVITY_WELL_LEVEL_SPECS = (
    (1,    120, 0.08, 14, 240, MAGENTA),
    (2,    150, 0.11, 16, 300, MAGENTA),
    (3,    180, 0.15, 18, 360, WHITE),
    (None, 220, 0.20, 20, 420, CYAN),
    (None, 300, 0.30, 24, 600, ORANGE),
)
# --- cosmetics (the well is drawn as a spinning vortex over a faint ring
# showing exactly how far its pull reaches - the field must be legible or the
# weapon reads as random motion).
# HUD label + powerup icon color, named so POWERUP_TYPES and GravityWells
# .LABEL_COLOR can never drift apart (the other weapons duplicate their
# palette constant inline; this one is the fifth, so it gets the tidy version).
GRAVITY_WELL_LABEL_COLOR = MAGENTA
GRAVITY_WELL_CORE_OUTLINE_WIDTH = 2
GRAVITY_WELL_FIELD_RING_WIDTH = 1
GRAVITY_WELL_SPIN_ARMS = 3             # spiral arms around the core
GRAVITY_WELL_SPIN_ARC_DEGREES = 120    # sweep of each arm
GRAVITY_WELL_SPIN_DEGREES_PER_FRAME = 6.0
GRAVITY_WELL_INFALL_INTERVAL = 8       # frames between infall particle puffs
GRAVITY_WELL_INFALL_PARTICLES = 2      # per puff
GRAVITY_WELL_INFALL_SPEED_RANGE = (2.0, 5.0)   # px/frame, straight inward
GRAVITY_WELL_COLLAPSE_PARTICLE_COUNT = 40
GRAVITY_WELL_COLLAPSE_SPEED_RANGE = (4.0, 9.0)  # px/frame, straight outward
GRAVITY_WELL_FRIENDLY_FIRE_MESSAGE = "CRUSHED BY YOUR OWN GRAVITY WELL!"

# ----------------------------------------------------------- homing missiles
# The sixth weapon: a rocket you fire and forget. One press launches one (or,
# from level 3, two) light gray cylinder(s) from the craft's tip; each one
# locks onto the nearest asteroid or UFO (wrap-aware, see
# entities/missile.rank_targets_by_distance) and steers into it. Anything it
# touches dies outright - a missile is a warhead, so the usual asteroid split
# rules are skipped, and the rock is destroyed whole.
#
# The flight law is deliberately the CRAFT's, not a new one: the spec gives
# the missile "the same ... acceleration/max speed characteristics as the
# player's ship" and "the same rotation rate", so MISSILE thrust reuses
# PLAYER_ACCELERATION / PLAYER_MAX_SPEED and MISSILE steering reuses
# PLAYER_ROTATION_SPEED. Nothing here duplicates those numbers; the missile
# entity imports them. Tuning the craft's flight model therefore re-tunes the
# missile weapon on purpose.
#
# Contracts worth knowing before tuning anything here:
#   - each missile carries its OWN fuel (MISSILE_FUEL_MAX, defined in the
#     fuel section below because it derives from FUEL_MAX), consumed at the
#     craft's rate while it thrusts. It never touches the craft's tank -
#     launching never subtracts from it, and missiles still fly when the
#     craft is on fumes - and a missile that runs dry coasts to a stop under
#     the craft's friction law instead of parking at speed. It still never
#     expires on distance the way a cannon shot does: it leaves play only by
#     hitting something, being shot down, or the end of the level;
#   - the warhead stays armed after the fuel is gone: ANY game object that
#     touches a spent missile (mines, wells, shots, rocks, saucers, out-of-
#     grace drops - even the craft, below power 5) still detonates it under
#     the usual rules. That keeps the thruster SFX loop keyed on ACTUAL
#     burning, not mere presence: it runs while the craft thrusts OR any
#     missile is still burning;
#   - missiles LEAD their lock (see MISSILE_LEAD_FACTOR below): they steer at
#     a point ahead of the target rather than at the target, recomputed every
#     frame, with the aim point never further AHEAD of the target than the
#     current missile-target gap (MISSILE_LEAD_MAX_TARGET_SPEED). Neither the
#     lead nor the aim point is ever drawn, per spec;
#   - NO IN-PLAY CAP, only a reload cadence. The press gate is the per-level
#     RELOAD below, not a count of live missiles - so a blocked press is a
#     press inside the reload window, and (like every other blocked
#     activation) it scores no shot and plays no sound;
#   - missiles are NOT immune to gravity-well pull, and their own crush cores
#     shoot them down like any other hazard;
#   - missiles pass through EACH OTHER (they never engage a sibling), and
#     below power 5 through nothing else: a missile that comes back around
#     onto the ship that fired it is a FRIENDLY FIRE game over.
#
# Geometry. The drawn silhouette is exactly MISSILE_LENGTH x MISSILE_WIDTH
# (a 20x6 cylinder with a chamfered nose so the heading is legible); the
# bounding circle used for EVERY collision check is MISSILE_RADIUS, half the
# length - the same "bounding circle, not exact shape" rule the craft and
# the UFOs live by.
MISSILE_LENGTH = 20                      # px, nose to tail
MISSILE_WIDTH = 6                        # px, across
MISSILE_RADIUS = 10                      # px, bounding circle for collisions
MISSILE_BODY_COLOR = LIGHT_GRAY          # spec: the missile itself is light
                                         # gray - DODGER_BLUE belongs to the
                                         # icon and the HUD, never the body
MISSILE_OUTLINE_COLOR = WHITE
# Frames after launch during which a missile cannot hit its own craft (the
# spec's grace period; it impacts everything else from frame one).
MISSILE_SELF_GRACE = 30
# Lead targeting (homing_missiles_enhancements.md - Target tracking): the
# missile steers at a point AHEAD of its target, offset along the target's
# velocity by
#     lead_distance = distance(missile, target) * target_speed * MISSILE_LEAD_FACTOR
# so the lead grows in direct proportion to BOTH the missile-target distance
# and the target's speed (approaching zero for a slow and/or near target) and
# is recomputed every frame as the two close. The factor is the inverse of
# the craft's top speed: at 8 px/frame the rocket covers the gap in
# distance/8 frames, and the target moves target_speed * (distance/8) in that
# time - the classic intercept estimate, expressed in numbers the spec
# already owns rather than a fresh magic number.
MISSILE_LEAD_FACTOR = 1.0 / PLAYER_MAX_SPEED
# The lead's CEILING, expressed as a target speed (see
# entities/missile.lead_point, which clamps the target speed to this before
# scaling). The formula's own consequence is that a target moving at exactly
# the missile's top speed gets a lead of one full gap, so clamping the speed
# here is equivalent to "never aim further AHEAD of the target than the
# missile-target distance itself".
#
# Why it needs clamping at all: ASTEROID_SPEED_INCREMENT_PER_LEVEL has no cap,
# so by roughly level 20 rocks outrun the 8 px/frame rocket and the raw
# formula returns a lead LARGER than the gap - an aim point flung out past the
# intercept it is supposed to be estimating, wrapping to wherever the torus
# puts it. A missile can physically never catch a target faster than itself,
# so the ceiling gives away no lead the guidance could actually have used.
MISSILE_LEAD_MAX_TARGET_SPEED = PLAYER_MAX_SPEED
#
# KNOWN LIMITATION (inherited from the spec, NOT a regression - filed as an
# issue). The formula drives the lead towards zero as target speed falls (the
# spec asks for exactly that: "a very slow and/or very near target has a lead
# distance approaching zero"), so a nearly-parked rock is still pursued
# dead-on. Pure pursuit at PLAYER_MAX_SPEED / PLAYER_ROTATION_SPEED turns in
# ~92 px, against a MISSILE_RADIUS + asteroid contact radius of ~50 px, so the
# rocket can circle such a target indefinitely. Measured over 200 randomly
# aimed shots: a stationary asteroid connects 73/200 (identical to the
# pre-enhancement pure-pursuit build), while a MOVING one is where leading
# pays - a 1.5 px/frame rock goes 119/200 -> 176/200 and an 8 px/frame rock
# 136/200 -> 196/200. Curing the parked case needs a term the spec forbids (a
# constant lead floor, or a turn-radius-aware aim offset).

# A two-missile salvo is launched side by side rather than exactly on top of
# itself, so a level-3 press is visibly two rockets. Purely cosmetic: every
# lock is chosen by the state's targeting pass, never by spawn position.
MISSILE_SALVO_LATERAL_OFFSET = 6         # px, each side of the craft's axis
# HUD label + powerup icon color, named so POWERUP_TYPES and HomingMissiles
# .LABEL_COLOR can never drift apart (same trick as GRAVITY_WELL_LABEL_COLOR).
MISSILE_LABEL_COLOR = DODGER_BLUE
# Power level at which the player becomes immune to their OWN missiles (they
# pass through the craft harmlessly). Keyed on the CURRENT weapon, exactly
# like the mine and gravity-well level-5 perks: switching weapons hands the
# old missiles their teeth back.
MISSILE_SELF_IMMUNE_POWER = 5
# One row per power level (index = power_level - 1):
#   (missiles per launch, reload frames between launches).
# The cadence is the ONLY press gate, and it is counted in frames of ACTIVE
# play (the weapon's update() never runs during the level intro or a pause).
# Level 3 buys a second rocket for the same 30-frame cadence - the pair locks
# onto the nearest and the next-nearest hazards - and level 4 halves the wait.
# Level 5 keeps level 4's cadence and adds the self-immunity perk above.
MISSILE_LEVEL_SPECS = (
    (1, 90),
    (1, 30),
    (2, 30),
    (2, 15),
    (2, 15),
)
# A missile shot down by the player's own cannon/laser/shield/mine blast, by
# an enemy bullet, or by a gravity well makes NO sound: sfx/README.md defines
# no "missile destroyed" cue, and inventing one would put an unexplained
# sample in the pack. It does scatter a little light-gray wreckage (see
# effects.particles.spawn_destruction_explosion) so an interception is at
# least visible.

# ------------------------------------------------------------------ powerups
POWERUP_RADIUS = 20                    # px
POWERUP_SPEED = 2                      # px/frame drift
POWERUP_INTERVAL = 30 * 60             # 1800 frames of active play
POWERUP_GRACE = 90                     # frames a fresh icon cannot be destroyed
POWERUP_SPAWN_ATTEMPTS = 50            # clearance-check tries for timer spawns
POWERUP_TYPES = (
    ("Cannon", YELLOW, "C"),           # (weapon name, icon color, label letter)
    ("Laser", LIGHT_BLUE, "L"),
    ("Shield", RED, "S"),
    # Shrapnel mine icon (spec: Powerups): brown circle, white "M". The name
    # matches ShrapnelMines.NAME so the HUD and powerup share one string.
    ("Shrapnel mines", BROWN, "M"),
    # Fifth weapon (not in the original spec's icon list): magenta circle,
    # white "G". The name matches GravityWells.NAME, as above.
    ("Gravity wells", GRAVITY_WELL_LABEL_COLOR, "G"),
    # Sixth weapon: dodger blue circle, white "H". The name matches
    # HomingMissiles.NAME, as above.
    ("Homing missiles", MISSILE_LABEL_COLOR, "H"),
)
POWERUP_COLORS = {name: color for name, color, _letter in POWERUP_TYPES}
POWERUP_LETTERS = {name: letter for name, _color, letter in POWERUP_TYPES}
# Chance of a powerup drop on every asteroid split/destruction event, by
# level; level 5+ clamps to the last entry (1%).
POWERUP_DROP_CHANCES = (0.08, 0.06, 0.04, 0.02, 0.01)

# --------------------------------------------------------------------- fuel
# The craft's tank (spec: "Fuel"): fresh games start full; one unit is
# consumed per frame the craft ACTUALLY thrusts; at 0 the craft cannot
# thrust at all (no acceleration, no exhaust puffs, no thruster sound -
# rotation and weapons keep working). Between levels the tank CARRIES OVER
# and receives a flat bonus; a brand-new game constructs a fresh craft,
# which is what "restores" it to max - level starts must NOT refill it.
FUEL_MAX = 600                             # units, a fresh game's tank
FUEL_CONSUMPTION_PER_FRAME = 1             # per thrusting frame
# The missile weapon's own tank (homing_missiles_enhancements.md - Fuel
# limit): every launch starts with HALF the craft's fresh-game fuel and is
# entirely independent of the craft's tank (launching never subtracts from
# it, and missiles cannot refuel - a fuel pod they touch still just
# detonates both). Lives here rather than in the missile section above
# because it derives from FUEL_MAX, which this section defines.
# Integer units on purpose: the craft's tank deals in whole units, and
# entities/missile clamps every burn at zero, so a fractional tank can never go
# negative even if FUEL_MAX or the rate stops being even (flooring the spec's
# FUEL_MAX / 2 is then at most one frame short of an exact half tank).
MISSILE_FUEL_MAX = FUEL_MAX // 2           # units, per missile at launch
FUEL_LEVEL_END_BONUS = 120                 # added on every level advance (clamped)
FUEL_POD_PICKUP = 60                       # added per pod collected (clamped)
# Passive regen granted when the player holds any weapon at power level 5.
# 5 units/second at 60 FPS = 1/12 unit per frame.
FUEL_MAX_POWER_REGEN_PER_FRAME = 5 / 60   # units/frame, capped at FUEL_MAX
# Independent per-event roll, applied to EVERY asteroid split or
# destruction event, whatever delivered the hit (spec: Fuel).
FUEL_POD_DROP_CHANCE = 0.02
# The pod itself (spec: Fuel): a rounded 20 px square drawn with a white
# border and a self-oscillating green fill. It drifts, wraps, and collides
# EXACTLY like a powerup icon, so the speed/grace constants are the shared
# powerup ones (POWERUP_SPEED, POWERUP_GRACE).
FUEL_POD_SIZE = 20                         # px, the drawn square
FUEL_POD_CORNER_RADIUS = 6
FUEL_POD_BORDER_WIDTH = 4                  # white border
# Bounding circle for ALL collision checks (spec: "Collision detection" -
# 12 px from the pod's center, regardless of the drawn square).
FUEL_POD_RADIUS = 12
# Fill color ping-pongs 0,128,0 -> 0,255,0 -> 0,128,0 ... at one green
# channel unit per frame (spec: Fuel).
FUEL_POD_GREEN_MIN = 128
FUEL_POD_GREEN_MAX = 255

# --------------------------------------------------------------------- UFO
# Per the spec ("Enemy UFOs"): a hostile that drifts in a straight line,
# deflects periodically, and fires at the craft. Every timer here is counted
# in frames of ACTIVE play, so pause (and level intros) suspend it for free.
UFO_OVAL_WIDTH = 60                    # px, saucer disc is 60 wide...
UFO_OVAL_HEIGHT = 18                   # ...by 18 tall (flat disc shape)
UFO_OUTLINE_WIDTH = 2                  # px, matches the other outlines
UFO_BODY_COLOR = (180, 180, 200)       # metallic silver-gray saucer body
UFO_DOME_WIDTH = 30                    # px, the dome on top of the disc
UFO_DOME_HEIGHT = 20                   # px, dome height
UFO_DOME_COLOR = (80, 220, 255)        # cyan-blue dome
UFO_LIGHT_COUNT = 6                    # colored lights around the disc rim
UFO_LIGHT_RADIUS = 3                   # px per light
UFO_LIGHT_COLORS = (YELLOW, GREEN, RED, CYAN)  # cycling rim light colors
UFO_RADIUS = 60                        # bounding circle (spec: Collision)
UFO_SPEED = 2                          # px/frame, straight-line drift
# A UFO has no velocity of its own - it drifts at the spec's constant 2
# px/frame along its heading - so anything that shoves it (a gravity well)
# accumulates a separate PUSH vector. This is that push's speed ceiling: the
# spec's own drift is never capped, only the external shove, so a well can
# definitely drag a saucer around but cannot launch it out of the game.
UFO_MAX_PUSH_SPEED = 5.0
UFO_SPAWN_ATTEMPTS = 50                # random tries for a safe spawn spot
UFO_MIN_INTERVAL = 15 * 60            # 900 frames (15s minimum between spawns)
UFO_MAX_INTERVAL = 60 * 60            # 3600 frames (60s maximum between spawns)
UFO_MAX_ACTIVE = 3                     # cap; an expired timer at cap just resets
UFO_DIRECTION_CHANGE_INTERVAL = 300    # frames between random deflections
UFO_TURN_MAX_DEGREES = 30              # max deflection, random left/right
UFO_FIRE_INTERVAL = 120                # frames between hostile shots
UFO_PROJECTILE_DISTANCE = 500          # half of the player's level 1 range
HOSTILE_FIRE_MESSAGE = "HOSTILE FIRE!"

# -------------------------------------------------------------------- debug
# --debug hotkeys: C/L/S/M/G/H spawn a powerup of that type (no cap), F
# spawns a fuel pod (no cap), U spawns a UFO if under the active cap. Spawned
# powerup and pod positions avoid the craft's safe distance.
DEBUG_SPAWN_ATTEMPTS = 50

# -------------------------------------------------------------- level intro
# "BEGIN LEVEL N" sequence at the start of every level (spec: Game Mode):
# full opacity for the hold, then a linear fade out.
LEVEL_INTRO_HOLD = 90                  # frames at full opacity
LEVEL_INTRO_FADE = 30                  # frames to fade to invisible

# -------------------------------------------------------------- starfield
# Subtle background in ALL modes (spec: "Starfield background"): static
# single-pixel grayscale stars whose brightness oscillates between
# STAR_MAX_BRIGHTNESS and 0. Each star keeps its own phase (random starting
# brightness and direction), which is what makes the field look "subtle"
# instead of the whole sky pulsing in lockstep.
STAR_COUNT_RANGE = (150, 300)         # random star count, per field
STAR_MAX_BRIGHTNESS = 192             # the top of the RGB oscillation
STAR_BRIGHTNESS_RATE = 0.001          # 0.1% of max brightness, per frame

# -------------------------------------------------------------- particles
# Cosmetic explosion debris (spec: Asteroids / Enemy UFOs). Particles have
# NO collision detection and do NOT screen-wrap: at 5-15 px/frame they fade
# to invisible well within a second or two, so wrapping would only cost
# money for no visible benefit.
PARTICLE_SIZE = 4                     # px, the square debris blocks (spec
                                      # gives no size; 2 looked single-pixel,
                                      # 4 reads as a deliberate explosion)
PARTICLE_SPEED_RANGE = (5, 15)        # px/frame, random direction per particle
PARTICLE_ALPHA_DECAY_RANGE = (0.03, 0.10)  # fraction of CURRENT alpha/frame
PARTICLE_COUNT_PER_RADIUS = 3         # an event spawns radius * 3 (40 -> 120)
SPLIT_PARTICLE_COLORS = (YELLOW, RED, ORANGE)   # one, random per particle
WRECKAGE_BRIGHTNESS_RANGE = (128, 255)  # mid-gray .. white, per particle
UFO_PARTICLE_COUNT = 100              # flat, per the spec

# --------------------------------------------------------------- thruster
# Rear-of-ship exhaust while Up is held (spec: "Thrusters"). Purely
# cosmetic: no collision detection, no screen wrap.
THRUSTER_PUFFS_PER_FRAME_RANGE = (2, 3)      # random count, per frame
THRUSTER_PUFF_RADIUS_RANGE = (3, 8)          # px, random per puff
THRUSTER_BACK_SPEED_RANGE = (6, 10)          # px/frame, added opposite the heading
THRUSTER_ALPHA_DECAY_RANGE = (0.03, 0.06)    # fraction of current alpha/frame
THRUSTER_COLORS = (YELLOW, ORANGE, RED)      # one, random per puff

# ------------------------------------------------------------------------ HUD
# Upper-right HUD (spec: "Heads-up display"). Everything is drawn at a single
# ~60% opacity (alpha 153) on a transparent surface.
HUD_WIDTH = 200
HUD_HEIGHT = 220                        # spec value; the Stage 10 fuel line
                                        # (always the LAST line) needs it
HUD_MARGIN = 10
HUD_CORNER_RADIUS = 12
HUD_BORDER_WIDTH = 4
HUD_ALPHA = 153                        # ~60% for border AND contents
HUD_FONT_SIZE = 18                     # "scale to fit": lines shrink to fit
HUD_LINE_SPACING = 18
HUD_TEXT_PADDING = 8
HUD_MIN_FONT_SIZE = 10                 # floor for the fit-to-width shrink
HUD_CHARGE_BAR_HEIGHT = 10             # px tall, inside its 18px line slot
