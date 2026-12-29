import Std

/-!
Scoped rational identities for Track F. Lean 4.29.0, Std only.
All quantities below are exact rationals. The claims concern these formulas,
not floating point code, training, fit quality or closed-loop performance.
-/
namespace TrackF

-- Wróbel (1), (11–14): h seconds, actual and observer use the same torque u.
-- e is true minus estimated. mL jumps by dL at the right boundary.
theorem wrobelError
    (w v s l x y z m u h dL r₁ r₂ rc k₁ k₂ k₃ k₄ : Rat) :
    let e := w - x
    (w + h*r₁*(u-s)) - (x + h*(r₁*(u-z)+k₁*e)) =
        e + h*(-r₁*(s-z)-k₁*e) ∧
    (v + h*r₂*(s-l)) - (y + h*(r₂*(z-m)+k₂*e)) =
        (v-y) + h*(r₂*((s-z)-(l-m))-k₂*e) ∧
    (s + h*rc*(w-v)) - (z + h*(rc*(x-y)+k₃*e)) =
        (s-z) + h*(rc*(e-(v-y))-k₃*e) ∧
    (l + dL) - (m + h*k₄*e) = (l-m) - h*k₄*e + dL := by
  grind

-- Wróbel (13–18). Input on the left is the cofactor expansion of
-- T1*T2*Tc*det(sI - A + K C). Denominators cleared in T2*(q2-1).
theorem wrobelPolePolynomial (s a p t₁ t₂ tc : Rat) :
    let q₁ := 4*a*p*t₁
    let q₂scaled := t₁-t₁*t₂*tc*(4*a^2+2)*p^2
    let q₃ := 4*a*p*t₁*(tc*t₂*p^2-1)
    let q₄ := -t₁*t₂*tc*p^4
    (s*t₁+q₁)*(t₂*tc*s^2+1)*s + q₃*s - q₂scaled*s^2 - q₄ =
        t₁*t₂*tc*(s^2+2*a*p*s+p^2)^2 := by
  grind

-- Wróbel (19,21). The same weights combine states and errors.
theorem wrobelFusion (t x y z a b c : Rat) (h : a+b+c = 1) :
    t - (a*x+b*y+c*z) = a*(t-x)+b*(t-y)+c*(t-z) := by
  grind

-- Wróbel (19–22). Every nonnegative normalized combination stays within
-- radius r of the shared signed component d, even after taking magnitudes.
theorem wrobelConvexBound
    (d x y z a b c r : Rat)
    (ha : 0 ≤ a) (hb : 0 ≤ b) (hc : 0 ≤ c) (hs : a+b+c = 1)
    (hx : -r ≤ x ∧ x ≤ r) (hy : -r ≤ y ∧ y ≤ r) (hz : -r ≤ z ∧ z ≤ r) :
    let e := a*(d+x) + b*(d+y) + c*(d+z)
    d.abs-r ≤ e.abs ∧ e.abs ≤ d.abs+r := by
  intro e
  have h1 := Rat.mul_le_mul_of_nonneg_left hx.1 ha
  have h2 := Rat.mul_le_mul_of_nonneg_left hx.2 ha
  have h3 := Rat.mul_le_mul_of_nonneg_left hy.1 hb
  have h4 := Rat.mul_le_mul_of_nonneg_left hy.2 hb
  have h5 := Rat.mul_le_mul_of_nonneg_left hz.1 hc
  have h6 := Rat.mul_le_mul_of_nonneg_left hz.2 hc
  have h7 : (a+b+c)*r = r := by rw [hs, Rat.one_mul]
  have h8 : (a+b+c)*d = d := by rw [hs, Rat.one_mul]
  have he : d-r ≤ e ∧ e ≤ d+r := by unfold e; grind
  by_cases hd : 0 ≤ d
  · rw [Rat.abs_of_nonneg hd]
    by_cases hp : 0 ≤ e
    · rw [Rat.abs_of_nonneg hp]
      grind
    · rw [Rat.abs_of_nonpos (x := e) (by grind)]
      grind
  · rw [Rat.abs_of_nonpos (x := d) (by grind)]
    by_cases hp : 0 ≤ e
    · rw [Rat.abs_of_nonneg hp]
      grind
    · rw [Rat.abs_of_nonpos (x := e) (by grind)]
      grind

-- Yan (14–17), drop the common factor 3p/2. x = id, q = iq, l = Ld.
theorem yanTorque (a b c d e l x q : Rat) :
    q*(d*q+e+(l-(a*q^2+b*q+c))*x) =
      -(a*x*q^3+(b*x-d)*q^2+(c*x-e)*q-l*q*x) := by
  grind

-- Yan (18–20). v is the tangent dq/dx on the current circle for q>0.
-- Given the tangent relation, convert the chain-rule expression to (20).
theorem yanStationarity (a b c d e l x q v : Rat) (h : q*v = -x) :
    let f := a*q^2+b*q+c
    let D := v*(d*q+e+(l-f)*x)+q*(d*v+l-f-(2*a*q+b)*v*x)
    (-q)*D = (l-3*a*q^2-2*b*q-c)*x^2 + (2*d*q+e)*x + (f-l)*q^2 := by
  grind

-- Yan (21). Conjugate form x = -2C/(B+z) without dividing by A.
theorem yanRoot (A B C z x : Rat) (hz : z^2 = B^2-4*A*C)
    (hn : B+z ≠ 0) (hx : x*(B+z) = -2*C) :
    A*x^2 + B*x + C = 0 := by
  have h : (B+z)^2 * (A*x^2 + B*x + C) = 0 := by grind
  grind

-- Yan. Numerators of a rational parametrization of the motoring quadrant.
-- z = t/(1-t), with t = -id/(Is+iq) in [0,1).
theorem yanCircle (r z : Rat) :
    let D := (1+z)^2 + z^2
    let X := -2*r*z*(1+z)
    let Y := r*(1+2*z)
    X^2 + Y^2 = r^2*D^2 := by
  grind

-- Yan. Clear D^4 in (20) before positive rescaling and a sign check.
theorem yanDenominator (a b c d e l x q D : Rat) :
    let X := x*D
    let Y := q*D
    D^4 * ((l-3*a*q^2-2*b*q-c)*x^2 + (2*d*q+e)*x + (a*q^2+b*q+c-l)*q^2) =
      ((l-c)*D^2-3*a*Y^2-2*b*Y*D)*X^2 +
      (2*d*Y+e*D)*X*D^2 + ((c-l)*D^2+b*Y*D+a*Y^2)*Y^2 := by
  grind

-- Kirchgässner (8). Two representative neighbors, one internal and
-- one measured. With unchanged k and g and P scaled by 100, normalized
-- temperature dynamics commute with the SI specialization.
theorem kirchgaessnerScale (t u b h k p g f : Rat) :
    t/100 + h*k*(p/100 + g*(u/100-t/100) + f*(b/100-t/100)) =
      (t + h*k*(p + g*(u-t) + f*(b-t)))/100 := by
  grind

-- Kirchgässner (8), initial temperature perturbation at fixed coefficients.
-- Shared boundary b and dissipated power P cancel in the difference.
theorem kirchgaessnerDetuning (t u T U b h k P g f : Rat) :
    let step := fun x y => x + h*k*(P + g*(y-x) + f*(b-x))
    step T U - step t u =
        (1-h*k*(g+f))*(T-t) + h*k*g*(U-u) := by
  grind

-- Sheng (4), reciprocal edge in the SI component. qi includes all
-- terms other than this edge. Multiply heat balance by k₁*k₂.
theorem shengReciprocal (t u h k₁ k₂ q₁ q₂ g : Rat) :
    let t' := t + h*k₁*(q₁+g*(u-t))
    let u' := u + h*k₂*(q₂+g*(t-u))
    k₂*(t'-t) + k₁*(u'-u) = h*k₁*k₂*(q₁+q₂) := by
  grind

-- Sheng (4). Translate all temperatures and scale both states, boundaries
-- and power by a common factor. Conductances and inverse capacities stay fixed.
theorem shengAffine (t u b h k p g f c scale : Rat) :
    let norm := fun x => scale*(x-c)
    let nextT := t + h*k*(p+g*(u-t)+f*(b-t))
    norm nextT = norm t + h*k*(scale*p+g*(norm u-norm t)+f*(norm b-norm t)) := by
  grind

-- Shared, conditional on nonnegative ports and a common temperature scale.
-- Δj are the other five temperatures minus the current coldest state.
theorem thermalMinimum (x hκ p g₁ g₂ g₃ g₄ g₅ Δ₁ Δ₂ Δ₃ Δ₄ Δ₅ : Rat)
    (h : 0 ≤ hκ) (hp : 0 ≤ p)
    (h₁ : 0 ≤ g₁ ∧ 0 ≤ Δ₁) (h₂ : 0 ≤ g₂ ∧ 0 ≤ Δ₂)
    (h₃ : 0 ≤ g₃ ∧ 0 ≤ Δ₃) (h₄ : 0 ≤ g₄ ∧ 0 ≤ Δ₄) (h₅ : 0 ≤ g₅ ∧ 0 ≤ Δ₅) :
    x ≤ x + hκ*(p+g₁*Δ₁+g₂*Δ₂+g₃*Δ₃+g₄*Δ₄+g₅*Δ₅) := by
  have i := Rat.add_nonneg hp (Rat.mul_nonneg h₁.1 h₁.2)
  have j := Rat.add_nonneg i (Rat.mul_nonneg h₂.1 h₂.2)
  have k := Rat.add_nonneg j (Rat.mul_nonneg h₃.1 h₃.2)
  have l := Rat.add_nonneg k (Rat.mul_nonneg h₄.1 h₄.2)
  have m := Rat.add_nonneg l (Rat.mul_nonneg h₅.1 h₅.2)
  have := Rat.mul_nonneg h m
  grind

end TrackF

#print axioms TrackF.wrobelError
#print axioms TrackF.wrobelPolePolynomial
#print axioms TrackF.wrobelFusion
#print axioms TrackF.wrobelConvexBound
#print axioms TrackF.yanTorque
#print axioms TrackF.yanStationarity
#print axioms TrackF.yanRoot
#print axioms TrackF.yanCircle
#print axioms TrackF.yanDenominator
#print axioms TrackF.kirchgaessnerScale
#print axioms TrackF.kirchgaessnerDetuning
#print axioms TrackF.shengReciprocal
#print axioms TrackF.shengAffine
#print axioms TrackF.thermalMinimum
