import Mathlib.Data.Complex.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

/-!
# Strict real-coefficient quadratic disk test

Only a statement about roots. We do not assume a root is real, distinct,
nonzero, or present in a particular scalar transfer function.
-/

namespace HuFSCD
noncomputable section

def Margins (u v : ℝ) : Prop :=
  0 < 1 + u + v ∧ 0 < 1 - u + v ∧ v < 1

def Quad (u v : ℝ) (z : ℂ) : ℂ := z ^ 2 + (u : ℂ) * z + (v : ℂ)

theorem real_root_strict {x u v : ℝ} (hm : Margins u v)
    (hx : x * x + u * x + v = 0) : x * x < 1 := by
  obtain ⟨plus, minus, hv⟩ := hm
  have upper : x < 1 := by
    by_contra hn
    have hx1 : 1 ≤ x := le_of_not_gt hn
    have h₁ := mul_pos (show 0 < x by linarith) plus
    have h₂ := mul_nonpos_of_nonpos_of_nonneg
      (show 1 - x ≤ 0 by linarith) (show 0 ≤ x - v by linarith)
    nlinarith only [hx, h₁, h₂]
  have lower : -1 < x := by
    by_contra hn
    have hx1 : x ≤ -1 := le_of_not_gt hn
    have h₁ := mul_neg_of_neg_of_pos (show x < 0 by linarith) minus
    have h₂ := mul_nonneg_of_nonpos_of_nonpos
      (show x + 1 ≤ 0 by linarith) (show x + v ≤ 0 by linarith)
    nlinarith only [hx, h₁, h₂]
  nlinarith only [mul_pos (sub_pos.mpr upper) (sub_pos.mpr lower)]

theorem quadratic_strict {u v : ℝ} (hm : Margins u v) {z : ℂ}
    (hz : Quad u v z = 0) : Complex.normSq z < 1 := by
  have hr : z.re * z.re - z.im * z.im + u * z.re + v = 0 := by
    simpa [Quad, pow_two] using congrArg Complex.re hz
  have hi : z.re * z.im + z.im * z.re + u * z.im = 0 := by
    simpa [Quad, pow_two] using congrArg Complex.im hz
  rw [Complex.normSq_apply]
  by_cases hy : z.im = 0
  · simp only [hy, zero_mul, sub_zero, add_zero] at hr ⊢
    exact real_root_strict hm hr
  · have hs : 2 * z.re + u = 0 := by
      exact (mul_eq_zero.mp (show (2 * z.re + u) * z.im = 0 by
        nlinarith only [hi])).resolve_right hy
    have hx : (2 * z.re + u) * z.re = 0 := by rw [hs, zero_mul]
    nlinarith only [hr, hx, hm.2.2]

theorem root_of_vieta {u v : ℝ} {r s : ℂ}
    (hs : r + s = -(u : ℂ)) (hp : r * s = (v : ℂ)) :
    Quad u v r = 0 ∧ Quad u v s = 0 := by
  have hu : (u : ℂ) = -(r + s) := by rw [hs, neg_neg]
  unfold Quad
  rw [hu, ← hp]
  constructor <;> ring

-- The converse takes a supplied root pair (including a repeated pair).
-- The forward proof above has no root-pair assumption.
theorem margins_of_vieta {u v : ℝ} {r s : ℂ}
    (hs : r + s = -(u : ℂ)) (hp : r * s = (v : ℂ))
    (hr : Complex.normSq r < 1) (ht : Complex.normSq s < 1) : Margins u v := by
  have hu : r.re + s.re = -u := by simpa using congrArg Complex.re hs
  have hi : r.im + s.im = 0 := by simpa using congrArg Complex.im hs
  have hv : r.re * s.re - r.im * s.im = v := by simpa using congrArg Complex.re hp
  have prod : v * v < 1 := by
    rw [← Complex.normSq_ofReal, ← hp, Complex.normSq_mul]
    exact lt_of_le_of_lt (mul_le_of_le_one_right (Complex.normSq_nonneg r) ht.le) hr
  rw [Complex.normSq_apply] at hr ht
  have hri := sq_nonneg r.im
  have hsi := sq_nonneg s.im
  have opp : r.im * s.im ≤ 0 := by
    rw [show s.im = -r.im by linarith only [hi]]
    nlinarith only [hri]
  have a := mul_pos (show 0 < 1 - r.re by nlinarith only [hr, hri])
    (show 0 < 1 - s.re by nlinarith only [ht, hsi])
  have b := mul_pos (show 0 < 1 + r.re by nlinarith only [hr, hri])
    (show 0 < 1 + s.re by nlinarith only [ht, hsi])
  exact ⟨by nlinarith only [hu, hv, a, opp], by nlinarith only [hu, hv, b, opp],
    by nlinarith only [prod]⟩

theorem gain_margins (a G : ℝ) :
    Margins (G * a - 1) (G * (1 - a)) ↔
    0 < G ∧ G * (2 * a - 1) < 2 ∧ G * (1 - a) < 1 := by
  unfold Margins
  rw [show 1 + (G * a - 1) + G * (1 - a) = G by ring,
    show 1 - (G * a - 1) + G * (1 - a) = 2 - G * (2 * a - 1) by ring,
    sub_pos]

theorem zero_gain_boundary (a : ℝ) : Quad (0 * a - 1) (0 * (1 - a)) 1 = 0 := by
  simp [Quad]

end
end HuFSCD
