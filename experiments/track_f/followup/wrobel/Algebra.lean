import Std

/-!
Wróbel. Exact rational, local statements used in the sensitivity study.
Variables with dimensions denote their numerical values in SI seconds and p.u.
No claim that the source simulator obeyed these equations. The finite numerical
enclosures and the translation from the paper are checked separately.
-/
namespace TrackFFollowup.Wrobel

-- Y=T1*e1, Z=T2*e2, S=es, L=P*ell, P=T2*Tc, V=-(Y+Z)/P.
-- K=4ap, D=(4a^2+2)p^2. du is an external increment divided by P.
-- These are Eq. (1),(11)-(18) after clearing denominators.
theorem normalize (Y Z S V ell P K D p h du : Rat) (hv : P*V = -Y-Z) :
    let Yn := Y + h*(-K*Y-S)
    let Zn := Z + h*(S-P*ell-K*(P*p^2-1)*Y)
    let Vn := V + h*(K*p^2*Y+ell)
    let Sn := S + h*(D*Y+V)
    let ln := ell + h*p^4*Y+du
    P*Vn = -Yn-Zn ∧
    P*Sn = P*S+h*((P*D-1)*Y-Z) ∧
    P*ln = P*ell+h*P*p^4*Y+P*du := by
  grind

-- Two independent initial columns. a,b are the load responses at P0
-- from the unit shaft and unit load, c,d are their shaft responses.
theorem endpoints (a b c d r : Rat) :
    r*a+b = (1-r)*b+r*(a+b) ∧
    c+r*d = (1-r)*c+r*(c+d) ∧
    a+r*b = (1-r)*a+r*(a+b) := by
  grind

theorem convexAbs (a b r : Rat) (hr : 0 ≤ r ∧ r ≤ 1) :
    ((1-r)*a+r*b).abs ≤ (1-r)*a.abs+r*b.abs := by
  have absBounds (x : Rat) : -x.abs ≤ x ∧ x ≤ x.abs := by
    by_cases hx : 0 ≤ x
    · rw [Rat.abs_of_nonneg hx]
      grind
    · rw [Rat.abs_of_nonpos (x := x) (by grind)]
      grind
  have hs : (0 : Rat) ≤ 1-r := by grind
  have h1 := Rat.mul_le_mul_of_nonneg_left (absBounds a).1 hs
  have h2 := Rat.mul_le_mul_of_nonneg_left (absBounds a).2 hs
  have h3 := Rat.mul_le_mul_of_nonneg_left (absBounds b).1 hr.1
  have h4 := Rat.mul_le_mul_of_nonneg_left (absBounds b).2 hr.1
  by_cases hn : 0 ≤ (1-r)*a+r*b
  · rw [Rat.abs_of_nonneg hn]
    grind
  · rw [Rat.abs_of_nonpos (x := (1-r)*a+r*b) (by grind)]
    grind

-- The large-P branch after applying the convolution gain bound.
-- X = shaft MAE, f = forced part, u,v = upper initial endpoints,
-- m = bank load MAE upper bound, a,b = bounds on weighted tail leakage.
theorem forceBound (X f u v m a b g r : Rat)
    (hx : X ≤ (1-r)*u+r*v+f)
    (hf : f ≤ g*(r*m+(1-r)*a+r*b)) :
    X ≤ (1-r)*(u+g*a)+r*(v+g*(m+b)) := by
  grind

-- A linear feasibility test for an observer bank initialized at (-3,0,3).
-- Common measurements, drive and gain preserve the midpoint relation.
theorem bankLine (a b c x y z slope : Rat)
    (hs : a+b+c = 1) (hx : x = y-3*slope) (hz : z = y+3*slope) :
    a*x+b*y+c*z = y+(3*c-3*a)*slope := by
  have lemma : (a+b+c)*y = y := by rw [hs, Rat.one_mul]
  grind

-- With these nonnegative rounded inputs, an exact Eq. (27) ratio cannot
-- reach the rounded lower edge. Denominators are cleared in all hypotheses.
theorem percentage (n d pct : Rat)
    (hn : 1000000*n ≤ 9950) (hd : 4695 ≤ 1000000*d)
    (hp : 21205 ≤ 100*pct) (heq : pct*d = 100*n) : False := by
  have hp' : 0 ≤ pct := by grind
  have h1 := Rat.mul_le_mul_of_nonneg_left hd hp'
  grind

end TrackFFollowup.Wrobel

#print axioms TrackFFollowup.Wrobel.normalize
#print axioms TrackFFollowup.Wrobel.endpoints
#print axioms TrackFFollowup.Wrobel.convexAbs
#print axioms TrackFFollowup.Wrobel.forceBound
#print axioms TrackFFollowup.Wrobel.bankLine
#print axioms TrackFFollowup.Wrobel.percentage
