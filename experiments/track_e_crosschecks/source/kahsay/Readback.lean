/- Source 10.3390/en18081914. Only the stated algebraic implications are proved.
   Coefficients, units, sampling, integration, image readings and numerical residuals
   are external to these lemmas. -/
import Std
open Lean.Grind
namespace KahsayReadback
variable {R : Type} [CommRing R]

-- Integrate PI and shaft balances over a finite window. U and W are the
-- integrals of motor and load speed. Rq is the integral of the speed request.
theorem area (ki tc dI dMs U W Rq baseTime : R)
    (pi : dI = ki*(Rq-U)) (shaft : tc*dMs = U-W) :
    ki*(baseTime-W) = ki*(baseTime-Rq)+dI+ki*tc*dMs := by
  grind

-- Reduced loop and Eq. 1, zero initial states. A, B and F can include
-- observer polynomials. No pole or stability condition is assumed.
theorem channels (s t1 t2 tc A B F w1 w2 ms me L : R)
    (loop : A*w1+B*s*ms=F)
    (motor : me=ms+t1*s*w1)
    (shaft : w1=w2+tc*s*ms)
    (load : ms=t2*s*w2+L) :
    let G := 1+t2*tc*s^2
    let D := A*G+B*t2*s^2
    D*w2=F-s*(tc*A+B)*L ∧ D*w1=G*F-s*B*L ∧
    D*ms=t2*s*F+A*L ∧ D*me=s*(t2+t1*G)*F+(A-t1*s^2*B)*L := by
  dsimp
  rw [← loop, motor, shaft, load]
  grind

-- Motor-speed transfer has one additional factor 1+T2*Tc*s^2.
-- For direct state feedback retuned from Eqs. 2-5, D-N has no linear term.
theorem noLinearTerm (s z w : R) :
    (s^2+2*z*w*s+w^2)^2 - (4*z*w^3*s+w^4) =
      s^2*(s^2+4*z*w*s+(2+4*z^2)*w^2) := by
  grind

section
variable {K : Type} [CommRing K] [LE K] [LT K] [Std.IsLinearOrder K]
    [Std.LawfulOrderLT K] [OrderedRing K]

-- Pointwise reverse triangle inequality for two errors against one comparator.
-- The Python check averages this inequality independently by channel.
theorem reverseTriangle (a b c x y d : K)
    (hx : x=c-a ∨ x=a-c) (hy : y=c-b ∨ y=b-c)
    (px : x≥0) (py : y≥0) (ab : a-b≤d) (ba : b-a≤d) :
    x-y≤d ∧ y-x≤d := by
  grind

-- Rounded entries for motor speed, f5 and f7 at twice nominal load time.
-- Units here are millionths of the speed base. The comparison is conditional
-- on an externally evaluated bound <= 1000, never introduced as measured data.
theorem tableThree (f5 f7 d : K)
    (upper : f5≤1650) (lower : f7≥2950)
    (reverse : f7-f5≤d) (numeric : d≤1000) : False := by
  grind
end
end KahsayReadback
#print axioms KahsayReadback.area
#print axioms KahsayReadback.channels
#print axioms KahsayReadback.noLinearTerm
#print axioms KahsayReadback.reverseTriangle
#print axioms KahsayReadback.tableThree
