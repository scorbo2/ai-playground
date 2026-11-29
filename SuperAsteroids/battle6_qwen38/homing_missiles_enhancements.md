# Homing missile enhancements

We are going to improve the existing "homing missile" weapon type in this game in two ways:

1. Better target tracking.
2. Introduce fuel limits.

All impact and destruction rules are the same as before. Homing missile power levels
and powerup rules remain the same as before.

## Target tracking

The current guidance system for homing missiles is extremely simple:

- lock on to the nearest target (asteroid or UFO) using torus distance.
- thrust constantly and steer towards that target.
- continue until impact.

Because of limitations in turn rate, and also missile physics/momentum,
this does not work very well. Firing a homing missile at a slow-moving
target often causes the missile to "orbit" the target, constantly turning
and thrusting, but never being able to actually hit it.

We're going to modify target tracking such that the missiles "lead the target".
That is, instead of aiming for the point where the target currently is, the
missile will aim for a point ahead of the target, using the target's current
direction and speed. The distance between the center of the target and the
point at which the missile is aimed is called the "lead distance".
The lead distance will vary in direct proportion to the
distance between the homing missile and the target, and the speed of the target:

- A slow-moving target has a smaller lead distance than a fast-moving target.
- A target far from the missile has a larger lead distance than a nearer target.
- A very slow and/or very near target has a lead distance approaching zero.

A simple scaling function can be used to determine the lead distance using the
above guidance.

Targeting should be wrap-aware. That is, a target that is heading off the
left side of the screen might have an aim point towards the right edge of the screen.

The lead distance should be updated dynamically as the distance between
the missile and the target changes. Since missile steering is already updated
per frame, we should get this behavior for free.

There is no visual indication of the aim point or the lead distance. There's
no need to try to display this to the user.

## Fuel limit

The current implementation explicitly gives homing missiles unlimited fuel. They simply
thrust constantly until they hit something (either the intended target or any other game
object that gets in the way).

We're going to modify homing missiles such that they start with a fixed amount of
fuel (`FUEL_MAX / 2` to give them half as much as the player craft starts with).
Each missile's fuel supply is completely independent of the player craft's fuel
supply. That is, launching a missile does not subtract from the player craft's
remaining fuel, and missiles can still be launched even if the player craft's
fuel supply is depleted. Missiles consume fuel at the same rate as the player craft.

Missiles cannot refuel. If a homing missile impacts a fuel pod, the same collision
and destruction rules apply - the missile does not refuel from the fuel pod.

When a missile's fuel is exhausted, it can no longer thrust. It is then subject
to the same gradual slowing and stopping rules as the player craft. The missile
will coast to a stop and will be unable to move on its own anymore.

However! The missile's warhead is still armed and dangerous! If any game object
(other than another homing missile, or the player craft if homing missiles are
at level 5) comes into contact with a fuel-depleted missile, the missile will explode,
with the same explosion and destruction rules as already exist.

There is no visual indication in the HUD or elsewhere as to how much fuel each missile
has remaining. The player will know that a missile's fuel is depleted when it stops
thrusting.

*Implementation note*: the current code plays the thruster sound effect on loop
if either the player craft is thrusting or at least one homing missile is in play.
This was based on an assumption that is no longer valid - in the old code,
a missile would thrust constantly until it hit something, at which point, the
missile is removed from play. With this new code, the audio handling must be adjusted
so that the thruster sound effect is played on loop if either the player craft
is thrustering, or if any homing missile is in play AND that missile is thrusting.

