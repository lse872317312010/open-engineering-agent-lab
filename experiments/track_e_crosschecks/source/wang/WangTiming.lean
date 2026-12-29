/- Conditional identities for Wang, Fang, Xu, DOI 10.3390/app15105476.
   s denotes the zero-initial differential operator in transformed equations.
   This checks the elimination over commutative rings. No analysis, recognition
   of diagrams, proof of the implementation, or identification of gains. -/
import Std

open Lean.Grind
namespace WangTiming
variable {R : Type} [CommRing R]

-- Generalized Eq. 28. Measurement = theta + eta, u = b0 T*, v is the
-- known/assumed feed into z2'. Use signed gains b_i for either innovation.
-- g=1, v=fn for the printed law; g=1, v=f for the alternative feed;
-- g=2, v=0 if the unknown in Eq. 28 is directly replaced by z3.
theorem esoTransfer (s g b1 b2 b3 theta eta p z1 z2 z3 v u f fn : R)
    (meas : p = z1 - (theta + eta))
    (plant : s^2*theta = f + fn + u)
    (first : s*z1 = z2 - b1*p)
    (second : s*z2 = g*z3 + v + u - b2*p)
    (third : s*z3 = -b3*p) :
    (s^3 + b1*s^2 + b2*s + g*b3)*z3 = b3*(f + fn - v + s^2*eta) := by
  have pre : (s^2+b1*s+b2)*p = g*z3+v-f-fn-s^2*eta := by
    calc
      _ = s*(s*z1+b1*p)+b2*p-s^2*theta-s^2*eta := by grind
      _ = g*z3+v-f-fn-s^2*eta := by
        have eq : s*z1+b1*p = z2 := by rw [first]; grind
        rw [eq, second, plant]
        grind
  calc
    _ = (s^2+b1*s+b2)*(s*z3)+g*b3*z3 := by grind
    _ = -b3*((s^2+b1*s+b2)*p)+g*b3*z3 := by rw [third]; grind
    _ = b3*(f+fn-v+s^2*eta) := by rw [pre]; grind

-- At a step of the held measurement, z1 is continuous. This is a jump
-- in z3', not in z3. The formula changes sign with the innovation.
theorem jump (z1 left right b3 dL dR : R)
    (before : dL = -b3*(z1-left)) (after : dR = -b3*(z1-right)) :
    dR - dL = b3*(right-left) := by
  rw [before, after]
  grind

-- A one-frame tear and a within-frame time skew are distinct effects.
-- m, r are the selected raw samples and dm, dr their quantization errors.
-- M, O use the older common frame; e0 is the true residual at its start.
theorem components (m r dm dr M O e0 now n : R) :
    (m+dm)-n*(r+dr)-now =
      (dm-n*dr) + ((m-n*r)-(M-n*O)) + ((M-n*O)-e0) + (e0-now) := by
  grind

-- Rigid response at rate w. At the first controller read after the first
-- transfer but before the second, m is current and r is from the prior
-- cycle, captured lag later relative to its cycle. A paired read uses
-- both from that prior cycle. The sign reverses for the reverse poll order.
theorem serial (t w period lag : R) :
    w*t-w*(t-period+lag) = w*(period-lag) ∧
    w*(t-period)-w*(t-period+lag) = -w*lag ∧
    w*(t-period+lag)-w*t = -w*(period-lag) ∧
    w*(t-period+lag)-w*(t-period) = w*lag := by
  grind

end WangTiming
#print axioms WangTiming.esoTransfer
#print axioms WangTiming.jump
#print axioms WangTiming.components
#print axioms WangTiming.serial
