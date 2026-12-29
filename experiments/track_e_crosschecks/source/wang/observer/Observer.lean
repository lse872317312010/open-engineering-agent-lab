/- Wang, Fang & Xu 10.3390/app15105476, Eqs. 26–31, 35.
   Algebraic identities only. The disturbance and input are prescribed together.
   Eq. 28 is read literally, including its fn input. -/
import Std
open Lean.Grind
namespace Observer
variable {R : Type} [CommRing R]

-- At rest with zero deflection, acceleration and speed estimate, let n_n = d,
-- h_n = d' and b0 T* = -d. Here d is the acceleration-domain f_n, not
-- the disturbance torque in Eq. 25. The identity holds at every time.
theorem cancelled (d b0 torque B b1 b2 b3 : R)
    (balance : b0 * torque = -d) :
    let fn := -b0 * 0 - b0 * B * (0-0) + d
    let e := (0:R) - 0
    fn = d ∧
    0 + fn + b0*torque = 0 ∧
    0 - b1*e = 0 ∧
    0 + fn + b0*torque - b2*e = 0 ∧
    -b3*e = 0 ∧
    0 - fn = -d := by
  dsimp
  grind

-- Applying the same normalized physical drive to Eq. 29 and taking e1n=e1,
-- the second state starts changing when d is nonzero. At z3=d it balances.
theorem distinct (d u b2 : R) (balance : u = -d) (nonzero : d ≠ 0) :
    0 - b2*0 + u ≠ 0 ∧ d - b2*0 + u = 0 ∧
    d + d + u - b2*0 ≠ 0 := by
  grind

-- With zero speed error and reference acceleration the printed control
-- can supply this balanced drive only under a particular PI memory.
theorem memory (d pi : R) :
    pi - (0 - (d + 0)) = -d ↔ pi = -(d+d) := by
  grind

-- Derivative of the optional unit rise r^2(3-2r) on 0 <= r <= 1
-- is 6r(1-r). Polynomial differentiation is external to this check.
theorem boundedRise {K : Type} [CommRing K] [LE K] [LT K] [Std.IsLinearOrder K]
    [Std.LawfulOrderLT K] [OrderedRing K] (r : K) (lo : 0 ≤ r) (hi : r ≤ 1) :
    0 ≤ r^2*(3-2*r) ∧ r^2*(3-2*r) ≤ 1 ∧
    0 ≤ 6*r*(1-r) ∧ 2*(6*r*(1-r)) ≤ 3 := by
  have a : 0 ≤ r^2 := OrderedRing.sq_nonneg
  have b : 0 ≤ (1-r)^2 := OrderedRing.sq_nonneg
  have c : 0 ≤ (1-2*r)^2 := OrderedRing.sq_nonneg
  have p := OrderedRing.mul_nonneg a (show 0 ≤ 3-2*r by grind)
  have q := OrderedRing.mul_nonneg b (show 0 ≤ 1+2*r by grind)
  have z := OrderedRing.mul_nonneg lo (show 0 ≤ 1-r by grind)
  grind

-- Normalize the steady residual by |d| > 0 and bandwidths by a common rate.
-- For every finite nonnegative C, cutoff and proposed tail threshold,
-- one admissible larger bandwidth violates the cleared inequality W^3 ≤ C.
theorem beyondAnyBound {K : Type} [CommRing K] [LE K] [LT K] [Std.IsLinearOrder K]
    [Std.LawfulOrderLT K] [OrderedRing K]
    (c cutoff start : K) (hc : 0 ≤ c) (hf : 0 ≤ cutoff) (hs : 0 ≤ start) :
    let w := 1+c+3*cutoff+start
    w > 0 ∧ w > 3*cutoff ∧ w > start ∧ w^3 > c := by
  let w := 1+c+3*cutoff+start
  have low : 1 ≤ w := by unfold w; grind
  have sq : 0 ≤ w^2 := OrderedRing.sq_nonneg
  have larger := OrderedRing.mul_nonneg (show 0 ≤ w-1 by grind)
    (show 0 ≤ w^2+w by grind)
  change w > 0 ∧ w > 3*cutoff ∧ w > start ∧ w^3 > c
  have high : c < w ∧ 3*cutoff < w ∧ start < w := by unfold w; grind
  grind

end Observer
#print axioms Observer.cancelled
#print axioms Observer.distinct
#print axioms Observer.memory
#print axioms Observer.boundedRise
#print axioms Observer.beyondAnyBound
