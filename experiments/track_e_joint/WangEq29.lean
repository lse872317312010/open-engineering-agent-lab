/- DOI 10.3390/app15105476, §§3.2.2–3.2.3. Selected algebra only.
   For a harmonic of the positive-innovation-error ESO let s=iν, e1 and e2
   be observer minus true state amplitudes, d=θ''−b₀u and v an extra feed.
   Eq.29 has v=0 after unifying subscripts. Eq.28 has v=fₙ. -/
import Std

open Lean.Grind
namespace WangEq29
variable {R : Type} [CommRing R]

theorem transfer (s w e1 e2 z3 v d : R)
    (a : s*e1 = e2-3*w*e1)
    (b : s*e2 = z3+v-d-3*w^2*e1)
    (c : s*z3 = -(w^3*e1)) :
    (s+w)^3*z3 = w^3*(d-v) := by
  have h : (s^2+3*w*s+3*w^2)*e1 = z3+v-d := by
    calc
      _ = s*(s*e1+3*w*e1)+3*w^2*e1 := by grind
      _ = s*e2+3*w^2*e1 := by rw [a]; grind
      _ = z3+v-d := by rw [b]; grind
  calc
    _ = (s^2+3*w*s+3*w^2)*(s*z3)+w^3*z3 := by grind
    _ = w^3*(z3-(s^2+3*w*s+3*w^2)*e1) := by rw [c]; grind
    _ = w^3*(d-v) := by rw [h]; grind

-- A+iB=(1+i r)^3. The two hypotheses are (A+iB)(x+i y)=1.
theorem errorNorm (A B x y : R) (re : A*x-B*y = 1) (im : A*y+B*x = 0) :
    ((x-1)^2+y^2)*(A^2+B^2) = (1-A)^2+B^2 := by
  calc
    _ = (A*x-B*y-A)^2 + (A*y+B*x-B)^2 := by grind
    _ = (1-A)^2+B^2 := by rw [re, im]; grind

theorem cubic (r : R) :
    (1-3*r^2)^2+(3*r-r^3)^2 = (1+r^2)^3 ∧
    (1-(1-3*r^2))^2+(3*r-r^3)^2 = r^2*(9+3*r^2+r^4) := by
  constructor <;> grind

variable {K : Type} [CommRing K] [LE K] [LT K] [Std.IsLinearOrder K]
    [Std.LawfulOrderLT K] [OrderedRing K]

-- Hence the squared relative error is at least (2r)^2 on 0 ≤ 3r ≤ 1.
theorem lower (r : K) (lo : 0 ≤ r) (hi : 3*r ≤ 1) :
    (2*r)^2*(1+r^2)^3 ≤ r^2*(9+3*r^2+r^4) := by
  have rs : 0 ≤ r^2 := OrderedRing.sq_nonneg
  have rf : 0 ≤ r^4 := by
    have h : 0 ≤ (r^2)^2 := OrderedRing.sq_nonneg
    grind
  have h := OrderedRing.mul_nonneg (show 0 ≤ 1-2*r by grind)
                                    (show 0 ≤ 1+2*r by grind)
  have k := OrderedRing.mul_nonneg h (show 0 ≤ 3+3*r^2+r^4 by grind)
  have m := OrderedRing.mul_nonneg rs (show 0 ≤ 2+(1-2*r)*(1+2*r)*(3+3*r^2+r^4) by grind)
  grind

-- W=w/ν, cutoff=ωc/ν, A=limsup|z3-d|/D. For any proposed
-- bandwidth-independent C and starting threshold M, this W beats both.
theorem beyond (C M cutoff : K)
    (hc : 0 ≤ C) (hm : 0 ≤ M) (hf : 0 ≤ cutoff) :
    let W := 4+C+M+3*cutoff
    W > 3 ∧ W > M ∧ W > 3*cutoff ∧ ∀ A : K, 2 ≤ A*W → C < A*W^3 := by
  let W := 4+C+M+3*cutoff
  change W > 3 ∧ W > M ∧ W > 3*cutoff ∧ _
  have h : 3+C < W := by unfold W; grind
  refine ⟨by grind, by unfold W; grind, by unfold W; grind, ?_⟩
  intro A ha
  have p := OrderedRing.mul_nonneg (show 0 ≤ W-1 by grind) (show 0 ≤ W by grind)
  have q := OrderedRing.mul_nonneg (show 0 ≤ A*W-2 by grind) (show 0 ≤ W^2 from OrderedRing.sq_nonneg)
  grind

end WangEq29
#print axioms WangEq29.transfer
#print axioms WangEq29.errorNorm
#print axioms WangEq29.cubic
#print axioms WangEq29.lower
#print axioms WangEq29.beyond
