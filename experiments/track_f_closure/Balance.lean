import Std

/-!
Exact rational implications. The hypotheses are part of every result.
These do not prove the numerical integrator, the measured inputs or author performance.
-/
namespace TrackFClosure

-- Exchange cancels on a cold cut. Both outside terms include nonnegative loss.
theorem coldPair (cy ct dy dt e fy ft : Rat)
    (hy : cy * dy = fy + e) (ht : ct * dt = ft - e)
    (py : 0 ≤ fy) (pt : 0 ≤ ft) : 0 ≤ cy * dy + ct * dt := by
  rw [hy, ht]
  grind

-- In microkelvin, u is a lower bound for the yoke drop, v an upper bound for
-- the tooth rise. The displayed-row witness uses u=7271 and v=1527.
theorem capacityRatio (cy ct dy dt u v : Rat)
    (hy : 0 ≤ cy) (ht : 0 ≤ ct)
    (hb : 0 ≤ cy * dy + ct * dt) (hu : dy ≤ -u) (hv : dt ≤ v) :
    cy * u ≤ ct * v := by
  have left := Rat.mul_le_mul_of_nonneg_left hu hy
  have right := Rat.mul_le_mul_of_nonneg_left hv ht
  grind

-- An equal-capacity fit either spends the separation gap or satisfies the cut.
-- All endpoint perturbations at most e change each increment by at most 2e.
theorem equalCapacity (dy dt u v gap e : Rat)
    (h : 2*e < gap → 0 ≤ dy + dt)
    (hy : dy ≤ -u + 2*e) (ht : dt ≤ v + 2*e) :
    gap ≤ 2*e ∨ u-v ≤ 4*e := by
  grind

-- An effective row of the held transition. "s" already sums neighbor f_ij T_j.
theorem missingBath (x ta fii others s q : Rat) :
    x + (s-others*x) + q + (1-fii-others)*(ta-x) =
      ta + fii*(x-ta) + (s-others*ta) + q := by
  grind

-- A cold-floor witness under the extra nonnegative self-weight assumption.
-- floor is a lower bound propagated through the left boundary temperatures.
theorem coldFloor (a b floor e newT : Rat)
    (hf : a-e ≤ floor) (hm : floor ≤ newT) (hu : newT ≤ b+e) :
    a-b ≤ 2*e := by
  grind

-- Zero-load, zero-command rotation of the undamped two-mass torsional mode.
theorem coast (x y c s : Rat) (hu : c^2 + s^2 = 1) :
    (c*x - s*y)^2 + (s*x + c*y)^2 = x^2 + y^2 := by
  have h := congrArg (fun z => z*(x^2+y^2)) hu
  grind

-- Clear denominators in the motor-speed window equation. Integrals i₁,i₂
-- satisfy integrated mean momentum and the shaft twist equation.
theorem meanSpeed (i₁ i₂ h t tc m₀ u ds v : Rat)
    (mean : 2*t*(i₁+i₂) = 4*t*h*m₀ + h^2*u)
    (twist : i₁-i₂ = tc*ds) (sample : h*v = i₁) :
    4*t*h*v = 4*t*h*m₀ + h^2*u + 2*t*tc*ds := by
  have hdiff := congrArg (fun z => 2*t*z) twist
  have hv := congrArg (fun z => 4*t*z) sample
  grind

-- If r₀,r₁ are the two fractional count remainders, differencing counts
-- incurs strictly less than one count of error even at a phase breakpoint.
theorem differenceError (r₀ r₁ : Rat)
    (h₀ : 0 ≤ r₀ ∧ r₀ < 1) (h₁ : 0 ≤ r₁ ∧ r₁ < 1) :
    -1 < r₀-r₁ ∧ r₀-r₁ < 1 := by
  grind

-- Torque divided by 3p/2. A adds the reciprocal term d*x to q flux.
-- B also adds the gradient of k*q*x^3. The rated current sets k=d/(6 Ir^2).
theorem torqueGap (d k x q fd fq : Rat) :
    let a := fd*q-(fq+d*x)*x
    let b := (fd+3*k*q*x^2)*q-(fq+d*x+k*x^3)*x
    a - (fd*q-fq*x) = -d*x^2 ∧ b-a = k*x^2*(3*q^2-x^2) := by
  grind

-- Signed CCW co-work of linear cross terms d*q, r*x. Axis-only primitives
-- telescope separately. r=0 is the naive extension, r=d is reciprocal.
theorem loopWork (d r lo hi a b : Rat) :
    r*hi*(b-a) + d*b*(lo-hi) + r*lo*(a-b) + d*a*(hi-lo) =
      (r-d)*(hi-lo)*(b-a) := by
  grind

end TrackFClosure

#print axioms TrackFClosure.coldPair
#print axioms TrackFClosure.capacityRatio
#print axioms TrackFClosure.equalCapacity
#print axioms TrackFClosure.missingBath
#print axioms TrackFClosure.coldFloor
#print axioms TrackFClosure.coast
#print axioms TrackFClosure.meanSpeed
#print axioms TrackFClosure.differenceError
#print axioms TrackFClosure.torqueGap
#print axioms TrackFClosure.loopWork
