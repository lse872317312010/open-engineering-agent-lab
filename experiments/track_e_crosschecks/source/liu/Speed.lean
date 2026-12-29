/- Liu §2.1, Eq. 1. A conditional check on angle-derived speed at one load event.
   T is electromagnetic torque minus viscous drag. L is the opposing load.
   J, h are inertia and step. All identities are scaled to avoid division.
   The simulated PMSM does not hold T constant. The residuals below measure
   departures from that local approximation. No ODE or convergence claim. -/
import Std
open Lean.Grind
namespace LiuSpeed
variable {R : Type} [CommRing R]

-- Left and right secants of a piecewise quadratic angle, written at the jump.
-- With the torque T locally frozen, the secant increment contains the average
-- load, while the rotor speed increment contains only the new load.
theorem halfImpulse (j h t l0 l1 w w1 th0 th th1 : R)
    (left : 2*j*(th - th0 - h*w) = -(h^2)*(t-l0))
    (right : 2*j*(th1 - th - h*w) = h^2*(t-l1))
    (step : j*(w1-w) = h*(t-l1)) :
    2*j*(th1-2*th+th0-h*(w1-w)) = h^2*(l1-l0) := by
  calc
    _ = 2*j*(th1 - th - h*w) - 2*j*(th - th0 - h*w) - 2*h*(j*(w1-w)) := by
      clear left right step
      grind
    _ = h^2*(l1-l0) := by
      rw [left, right, step]
      clear left right step
      grind

-- General identity in torque units. s0 and s1 are consecutive secants,
-- q is the inverse step. a,b,c are the three measured residuals.
theorem residual (j q t l0 l1 w w1 s0 s1 a b c : R)
    (left : a = 2*j*q*(s0-w) + (t-l0))
    (right : b = 2*j*q*(s1-w) - (t-l1))
    (step : c = j*q*(w1-w) - (t-l1)) :
    j*q*(2*(s1-s0)-2*(w1-w)) - (l1-l0) = b-a-2*c := by
  rw [left, right, step]
  clear left right step
  grind

end LiuSpeed
#print axioms LiuSpeed.halfImpulse
#print axioms LiuSpeed.residual
