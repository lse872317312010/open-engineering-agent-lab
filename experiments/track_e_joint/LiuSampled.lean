/- Liu, DOI 10.3390/en17122974. A sampled, isolated Eq. 8 witness.
   Eq. 10 gain comparisons use H₂=1. True speed, current and disturbance are zero.
   Only the synthetic witness changes a4, not the Table 3 controller.
   The signed square root is constrained on both states by the relation below.
   No continuous-time or complete feedback stability result is asserted. -/
import Std

namespace LiuSampled

def gainPass (a4 : Rat) : Prop :=
  let a1 : Rat := 100
  let a2 : Rat := 30
  let a3 : Rat := 300
  let H : Rat := 1
  let D := 4*a1^2*a3 - 12*H*a1^2 - 8*H^2
  let N := (3*a1^2+9*H)^2
  D > 0 ∧ a4*D > (2*D+N)*a2^2

theorem gainTest : gainPass 127700 ∧ ¬gainPass 50 := by
  unfold gainPass
  decide +kernel

abbrev State := Rat × Rat

def left : State := (-1/441, -130/441)
def right : State := (1/441, 130/441)

-- d = measured speed - h = -h. s and y witness its sign and signed square root.
def euler (a4 : Rat) (p : State) (s y : Rat) (q : State) : Prop :=
  let d := -p.1
  let T : Rat := 1/1000
  ((d > 0 ∧ s = 1 ∧ y > 0) ∨ (d < 0 ∧ s = -1 ∧ y < 0)) ∧
  y*y = s*d ∧
  q.1 = p.1 + T*(p.2 + 100*y + 30*d) ∧
  q.2 = p.2 + T*(300*s + a4*d)

theorem twoCycle :
    left ≠ right ∧ left.1 ≠ 0 ∧ right.1 ≠ 0 ∧
    euler 127700 left 1 (1/21) right ∧
    euler 127700 right (-1) (-1/21) left := by
  unfold euler
  decide +kernel

-- Same initial state, wrong a4 by one unit. The transition no longer holds.
theorem perturbed : ¬ euler 127701 left 1 (1/21) right := by
  unfold euler
  decide +kernel

-- Input conjugacy: virtual current maps to the same physical acceleration.
-- q is virtual current, iq is physical, J inertia, kt torque constant and
-- b motor viscous drag. A, beta are the source coefficients, w measured speed.
open Lean.Grind in
theorem measuredPort {R : Type} [CommRing R]
    (J kt b A beta w q iq : R)
    (input : J*A*q = kt*iq + (J*beta-b)*w) :
    J*(A*q-beta*w) = kt*iq-b*w := by grind

open Lean.Grind in
theorem commandPort {R : Type} [CommRing R]
    (J kt b A beta w q iq accel : R)
    (source : A*q = accel+beta*w)
    (output : kt*iq = J*A*q+(b-J*beta)*w) :
    kt*iq = J*accel+b*w := by grind

end LiuSampled

#print axioms LiuSampled.gainTest
#print axioms LiuSampled.twoCycle
#print axioms LiuSampled.perturbed
#print axioms LiuSampled.measuredPort
#print axioms LiuSampled.commandPort
