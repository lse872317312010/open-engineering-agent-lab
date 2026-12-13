import Mathlib.LinearAlgebra.Matrix.Determinant.Basic
import HuFSCD.Schur

/-!
# Internal modes with two issued words and one queued half-cycle

State order is (current, memory, previous error, pending word).
The clock assumption is a current sample at the beginning of the tick.
The first hold applies w, the second applies c*m⁺ + d*m.
-/

namespace HuFSCD
noncomputable section

open Matrix
open scoped ComplexConjugate

def tick (P Q A B c d e K : ℂ) : Matrix (Fin 4) (Fin 4) ℂ :=
  !![P - A * c * K, A * (c + d), -(A * c * K * Q), B;
     -K, 1, -(K * Q), 0;
     -1, 0, 0, 0;
     -(e * K), e, -(e * K * Q), 0]

theorem tick_eq (P Q A B c d e K i m x w : ℂ) :
    (tick P Q A B c d e K) *ᵥ ![i, m, x, w] =
      ![P * i + A * (c * (m - K * (i + Q * x)) + d * m) + B * w,
        m - K * (i + Q * x), -i, e * (m - K * (i + Q * x))] := by
  funext j
  refine Fin.cases ?_ (fun j => ?_) j
  · simp [tick, mulVec, dotProduct, Fin.sum_univ_four]
    ring
  refine Fin.cases ?_ (fun j => ?_) j
  · simp [tick, mulVec, dotProduct, Fin.sum_univ_four]
    ring
  refine Fin.cases ?_ (fun j => ?_) j
  · simp [tick, mulVec, dotProduct, Fin.sum_univ_four]
  rw [Fin.eq_zero j]
  simp [tick, mulVec, dotProduct, Fin.sum_univ_four]
  ring

def pencil (P Q A B c d e K z : ℂ) : ℂ :=
  (z • (1 : Matrix (Fin 4) (Fin 4) ℂ) - tick P Q A B c d e K).det

set_option maxHeartbeats 1000000 in
theorem delayed_det (P Q A B c d e K z : ℂ) :
    pencil P Q A B c d e K z =
    z * (z * (z - P) * (z - 1) + K * (z - Q) * (A * c * z + (A * d + B * e))) := by
  unfold pencil
  rw [Matrix.det_succ_row_zero]
  simp [Fin.sum_univ_four, Matrix.det_fin_three, Matrix.one_apply, tick,
    show (1 : Fin 4).succAbove 2 = 3 from rfl,
    show (2 : Fin 4).succAbove 1 = 1 from rfl,
    show (2 : Fin 4).succAbove 2 = 3 from rfl,
    show (3 : Fin 4).succAbove 1 = 1 from rfl,
    show (3 : Fin 4).succAbove 2 = 2 from rfl,
    show (2 : Fin 3).succ = 3 from rfl]
  ring

theorem matched_det (P A B c d e K z : ℂ) :
    pencil P P A B c d e K z =
      z * (z - P) * (z ^ 2 + (K * (A * c) - 1) * z + K * (A * d + B * e)) := by
  rw [delayed_det]
  ring

theorem retained_modes (P A B c d e K : ℂ) :
    pencil P P A B c d e K 0 = 0 ∧ pencil P P A B c d e K P = 0 := by
  simp [matched_det]

-- s = 1/L and t = 1/T, with physical H and J measured in seconds.
-- Multiplication throughout: the algebra remains valid at a singular normalizer.
theorem physical_holds (H J : ℂ) (s t : ℝ) :
    (s * H) * (2 * t * conj H) = ((s * t * (2 * Complex.normSq H) : ℝ) : ℂ) ∧
    (s * H) * (t * conj (J - H)) + (s * J) * (t * conj (H + J)) =
      ((s * t * (Complex.normSq (H + J) - 2 * Complex.normSq H) : ℝ) : ℂ) := by
  simp only [Complex.ofReal_mul, Complex.ofReal_sub, Complex.ofReal_ofNat,
    Complex.normSq_eq_conj_mul_self, map_add, map_sub]
  constructor <;> ring

def StrictLoop (P A B c d e K : ℂ) : Prop :=
  ∀ z : ℂ, pencil P P A B c d e K z = 0 → Complex.normSq z < 1

theorem closed_loop_strict {P A B c d e K : ℂ} {u v : ℝ}
    (hc : K * (A * c) - 1 = (u : ℂ)) (hd : K * (A * d + B * e) = (v : ℂ))
    (hp : Complex.normSq P < 1) (hm : Margins u v) :
    StrictLoop P A B c d e K := by
  intro z hz
  rw [matched_det, hc, hd] at hz
  rcases mul_eq_zero.mp hz with h | h
  · rcases mul_eq_zero.mp h with h0 | hP
    · simp [h0]
    · rwa [sub_eq_zero.mp hP]
  · exact quadratic_strict hm h

theorem strict_iff_of_vieta {P A B c d e K r s : ℂ} {u v : ℝ}
    (hc : K * (A * c) - 1 = (u : ℂ)) (hd : K * (A * d + B * e) = (v : ℂ))
    (hs : r + s = -(u : ℂ)) (hpr : r * s = (v : ℂ)) :
    StrictLoop P A B c d e K ↔ Complex.normSq P < 1 ∧ Margins u v := by
  constructor
  · intro loop
    have forces : ∀ z, Quad u v z = 0 → Complex.normSq z < 1 := by
      intro z hz
      apply loop
      rw [matched_det, hc, hd]
      exact mul_eq_zero_of_right _ hz
    obtain ⟨hr, ht⟩ := root_of_vieta hs hpr
    exact ⟨loop P (retained_modes P A B c d e K).2,
      margins_of_vieta hs hpr (forces r hr) (forces s ht)⟩
  · rintro ⟨hp, hm⟩
    exact closed_loop_strict hc hd hp hm

-- Supply a normalization *equation* to keep zero denominators visible.
-- G is the dimensionless gain, a the fraction of the constant coefficient.
theorem physical_strict {P H J : ℂ} {s t k G a : ℝ}
    (hp : Complex.normSq P < 1)
    (hn : 0 < Complex.normSq (H + J))
    (hk : k * (s * t * Complex.normSq (H + J)) = G)
    (ha : a = 2 * Complex.normSq H / Complex.normSq (H + J))
    (hg : 0 < G ∧ G * (2 * a - 1) < 2 ∧ G * (1 - a) < 1) :
    StrictLoop P (s * H) (s * J) (2 * t * conj H) (t * conj (J - H))
      (t * conj (H + J)) k := by
  have ha' : 2 * Complex.normSq H = a * Complex.normSq (H + J) :=
    ((eq_div_iff hn.ne').mp ha).symm
  obtain ⟨h₁, h₂⟩ := physical_holds H J s t
  apply closed_loop_strict _ _ hp ((gain_margins a G).mpr hg)
  · rw [h₁, ← hk, ha']
    simp only [Complex.ofReal_sub, Complex.ofReal_mul, Complex.ofReal_one]
    ring
  · rw [h₂, ← hk, ha']
    simp only [Complex.ofReal_sub, Complex.ofReal_mul, Complex.ofReal_one]
    ring

theorem unstable_hidden_example :
    ¬ StrictLoop (9 / 8) 1 (1 / 2) 2 (-1 / 2) (3 / 2) (1 / 4) := by
  intro loop
  have h := loop _ (retained_modes _ _ _ _ _ _ _).2
  norm_num [Complex.normSq_div] at h

end
end HuFSCD
