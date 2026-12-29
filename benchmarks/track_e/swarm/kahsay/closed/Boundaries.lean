/- Necessary conditions at a constant equilibrium, in SI with integer-scaled
   coefficients. No implication that a software reference clamp binds the
   measured current, or that a sampled transient is at equilibrium. -/
import Std
open Lean.Grind
namespace KahsaySynthetic
section
variable {K : Type} [CommRing K] [LE K] [LT K] [Std.IsLinearOrder K]
    [Std.LawfulOrderLT K] [OrderedRing K]

-- With id = 0 and ideal q-current tracking, 1.5 A cannot produce
-- the requested 0.65 N m. 315 mN m/A is the nonsalient PMSM torque factor.
theorem overload (iq me shaft : K)
    (cap : 2*iq ≤ 3) (torque : 1000*me = 315*iq)
    (stationaryMotor : me = shaft) (stationaryLoad : 1000*shaft = 650) :
    False := by
  grind

-- At omega = 50 rad/s, we = 350 rad/s. vq = R*iq + 0.28*id + 10.50 V.
-- Even allowing id down to -10 A is insufficient at a 12 V dc link.
-- The d-axis lower bound and nonnegative resistive term are explicit premises.
theorem lowBus (id vq resistive : K)
    (field : id ≥ -10) (drop : resistive ≥ 0)
    (equilibrium : 100*vq = 100*resistive + 28*id + 1050)
    (voltage : 3*vq^2 ≤ 12^2) : False := by
  have v : vq > 7 := by grind
  have sq : (vq-7)^2 ≥ 0 := OrderedRing.sq_nonneg
  grind

end
variable {K : Type} [CommRing K]

-- Conversion from normalized speed to SI for both shaft and inertial terms.
-- Normalized rates s_dot and w_dot convert using M and Omega respectively.
theorem scaledTerms (omega base tc t1 jm stiffness dw ds u m slip : K)
    (inertia : jm*omega = t1*base)
    (spring : stiffness*omega*tc = base)
    (acc : t1*dw = u-m)
    (rate : tc*ds = slip) :
    jm*(omega*dw) = base*(u-m) ∧ stiffness*(omega*slip) = base*ds := by
  grind
end KahsaySynthetic
#print axioms KahsaySynthetic.overload
#print axioms KahsaySynthetic.lowBus
#print axioms KahsaySynthetic.scaledTerms
