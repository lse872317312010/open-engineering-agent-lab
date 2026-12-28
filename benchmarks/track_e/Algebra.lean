/- Track E. Run with Lean 4.29.0, the version pinned by formal/hu-fscd.
   These are algebraic implications of the stated transcriptions. No claim
   about numerical code, missing coefficients, dynamics or convergence. -/
import Std

open Lean.Grind
namespace TrackE
variable {R : Type} [CommRing R]

-- Zhang (1), with OEAL's load_nm = -TL. The third summand is spring power.
theorem shaftPower (wm wl tm ts tl : R) :
    wm * (tm - ts) + wl * (ts - (-tl)) + ts * (wm - wl) = wm * tm + wl * tl := by
  grind

-- Zhang (5), corrected (8), (13)-(16). s is normalized by wa.
theorem ip (s a b : R) :
    s^2 * (s^2 + 1 + 4*a*b) + (2*(a+b)*s+1) * (s^2+1) =
      (s^2+2*a*s+1) * (s^2+2*b*s+1) := by
  grind

-- (18), (21), (28)-(34). q=w1/wa, q^4=1+R, a=zeta1, b=zeta2.
-- Multiply the normalized characteristic by q*(1+2*(a+b)).
theorem ipf (s q a b : R) (eq34 : (b+1)*(2*a-(q^2-1)) = a*(q^2+1)) :
    s^2 * (s+q*(1+2*(a+b))) * (s^2+q^4) +
        (q^4*(1+2*(a+b))*s+q^5) * (s^2+1) =
      (s+q) * (s^2+2*a*q*s+q^2) * (s^2+2*b*q*s+q^2) := by
  have h : (q^2-1)*(1+a+b) = 2*a*b := by grind
  have zero : 2*q^2*s^2*(s+q) * ((q^2-1)*(1+a+b) - 2*a*b) = 0 := by
    rw [h]
    grind
  grind

theorem kpFourth (q r : R) (h : q^4 = 1+r) : (q^3)^4 = (1+r)^3 := by
  rw [← h]
  grind

-- R=3/4. Upper rounding edge of Table 3 versus the exact fourth power 343/64.
theorem table3 :
    521500^4*64 < (1521523:Nat)^4*64 ∧
    1521523^4*64 < (343:Nat)*1000000^4 ∧
    (343:Nat)*1000000^4 < 1521524^4*64 := by decide

-- Liu (6), (11)-(13), ideal current tracking. "input" means alpha_n*iq.
-- With a minus before i2 in (13), the composite state has a PLUS sign.
theorem ctaState (acc input friction rho est forcing i1 i2 : R)
    (cmd : input = forcing+i1+acc+friction-est)
    (printed : acc-input+friction-rho = -forcing-i2) :
    i2 = i1+(rho-est) := by
  grind

-- (10), Table 3 proposed gains. Clear a1^2 in the a3 bound. The
-- resulting hypothesis gives a positive denominator d in the a4 bound.
theorem observerBound {K : Type} [CommRing K] [LE K] [LT K] [Std.IsLinearOrder K]
    [Std.LawfulOrderLT K] [OrderedRing K]
    (h : K) (a3 : 300*(100:K)^2 > 3*h*100^2 + 2*h^2) :
    let d := 4*(100:K)^2*300 - 12*h*100^2 - 8*h^2
    let n := (3*(100:K)^2+9*h)^2
    d > 0 ∧ ¬ (50*d > (2*d+n)*(30:K)^2) := by
  dsimp
  have hn : (3*(100:K)^2+9*h)^2 ≥ 0 := OrderedRing.sq_nonneg
  grind

-- Wang (27),(28) at exact estimation, and (35) at zero PI output.
-- b0*Te = -(aRef-(fn+f)); this is a substitution, not a proposed repair.
theorem esoResidual (f fn u : R) :
    (fn+fn+u) - (f+fn+u) = fn-f := by
  grind

theorem lsefResidual (f fn aRef : R) :
    (f+fn + (-(aRef-(fn+f)))) - aRef = 2*(fn+f-aRef) := by
  grind

-- Wang (14)-(17),(26)-(27),(35). Hypothetical conversion from force to
-- acceleration folded into km and kc. Keep both implicit coefficients.
theorem implicitAcceleration (a ar v km kc fn drive pi aRef : R)
    (plant : a = km*(a-81*ar)+kc*v+fn+drive)
    (cmd : drive = pi-(aRef-(fn+(km*(a-81*ar)+kc*v)))) :
    (1-km)*a = kc*v+fn+drive-81*km*ar ∧
    (1-2*km)*a = 2*(kc*v+fn-81*km*ar)+pi-aRef := by
  grind

-- Kahsay (1)-(5), Fig. 3, exact shaft feedback. Clear T2 in k1.
theorem twoMass (s t1 t2 tc w z : R) :
    let kp := 4*z*w^3*t1*t2*tc
    let ki := w^4*t1*t2*tc
    let k1t2 := (2*w^2+4*z^2*w^2)*t1*tc*t2-w^4*t1*t2^2*tc^2-t1-t2
    let k4 := 4*z*w*t1*tc-4*z*w^3*t1*t2*tc^2
    t1*s^2*(1+t2*tc*s^2) + (kp*s+ki)*(1+t2*tc*s^2) +
      (t2+k1t2+k4*t2*s)*s^2 = t1*t2*tc*(s^2+2*z*w*s+w^2)^2 := by
  dsimp
  grind

-- Fig. 4 as drawn. A stationary, exact observer has zero error and
-- zero speed derivative. Together with (1) at constant speed this forces mL=0.
theorem drawnObserver (q1 err shaft load : R) (exactSpeed : err = 0)
    (stationary : q1*err - shaft = 0) (balance : shaft-load = 0) :
    load = 0 := by
  grind

end TrackE
#print axioms TrackE.shaftPower
#print axioms TrackE.ip
#print axioms TrackE.ipf
#print axioms TrackE.kpFourth
#print axioms TrackE.table3
#print axioms TrackE.ctaState
#print axioms TrackE.observerBound
#print axioms TrackE.esoResidual
#print axioms TrackE.lsefResidual
#print axioms TrackE.implicitAcceleration
#print axioms TrackE.twoMass
#print axioms TrackE.drawnObserver
