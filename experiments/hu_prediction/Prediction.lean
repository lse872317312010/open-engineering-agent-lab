import OneStep
import HuFSCD.Schur

/-!
# One feasible tick with model-based propagation of a past sample

All states are complex dq perturbations evaluated in the rotating coordinates
at their own timestamps. The pending second word is shared by both trajectories.
The two second-half rotations multiply to u. We assume a constant common bias,
and an interior one-step allocation on every tick under consideration.
-/

namespace HuPrediction
noncomputable section

def tr (a n y : ℝ) : ℝ := a ^ 2 - y * n ^ 2
def det (a n x y : ℝ) : ℝ := a * n ^ 2 * (x - y)

/-- The last part of the stationary hold sees the same word in the sample frame. -/
theorem split_hold (i w v t l m r : ℂ) :
    t * m * (v * l * i + v * (1 - l) * r * w) + t * (1 - m) * r * (v * w) =
      (v * t) * (l * m) * i + (v * t) * (1 - l * m) * r * w := by ring

theorem feedback_step (a n d x y : ℝ) (i j w u b : ℂ)
    (zero : (u * n) ^ 2 * j + b * w = 0) :
    (u * a) * (u * a * i) + x * b * w = u ^ 2 * (a ^ 2 * i - x * n ^ 2 * j) ∧
    (u * d) * (u * a * i) + y * b * w = u ^ 2 * (a * d * i - y * n ^ 2 * j) := by
  have inh : b * w = -((u * n) ^ 2 * j) := by
    apply eq_neg_of_add_eq_zero_left
    rwa [add_comm]
  rw [mul_assoc (x : ℂ) b w, mul_assoc (y : ℂ) b w, inh]
  constructor <;> ring

theorem hold_det (a n d x y : ℝ)
    (hx : x * (1 - n) = 1 - a) (hy : y * (1 - n) = 1 - d) :
    a ^ 2 * (-(y * n ^ 2)) - (-(x * n ^ 2)) * (a * d) = det a n x y := by
  have simplify : x * d - a * y = x - y := by
    rw [show a = 1 - x * (1 - n) by linarith,
        show d = 1 - y * (1 - n) by linarith]
    ring
  unfold det
  rw [← simplify]
  ring

theorem characteristic (a n d x y : ℝ) (z : ℂ)
    (hx : x * (1 - n) = 1 - a) (hy : y * (1 - n) = 1 - d) :
    (z - a ^ 2) * (z + y * n ^ 2) - (x * n ^ 2 : ℂ) * (-(a * d : ℂ)) =
    HuFSCD.Quad (-(tr a n y)) (det a n x y) z := by
  unfold HuFSCD.Quad tr
  rw [← hold_det a n d x y hx hy]
  push_cast
  ring

theorem no_age (a n x : ℝ) (z : ℂ) :
    HuFSCD.Quad (-(tr a n x)) (det a n x x) z =
      z * (z - HuReturn.factor a n x) := by
  unfold HuFSCD.Quad tr det HuReturn.factor
  push_cast
  ring

theorem exact_L (n : ℝ) (z : ℂ) :
    HuFSCD.Quad (-(tr n n 1)) (det n n 1 1) z = z ^ 2 := by
  rw [no_age]
  simp [HuReturn.factor, pow_two]

theorem first_margin (a n x y : ℝ)
    (a0 : 0 < a) (a1 : a < 1) (x0 : 0 < x) (y0 : 0 < y) :
    0 < 1 + -(tr a n y) + det a n x y := by
  have av := mul_pos (sub_pos.mpr a1) (add_pos (show (0:ℝ) < 1 by norm_num) a0)
  have rest := mul_nonneg (sq_nonneg n)
    (add_nonneg (mul_nonneg (sub_pos.mpr a1).le y0.le) (mul_nonneg a0.le x0.le))
  unfold tr det
  linarith only [av, rest]

theorem opposite_order (a n x y z : ℝ)
    (a0 : 0 < a) (n0 : 0 < n) (decreases : z < y) :
    1 + tr a n y + det a n x y < 1 + tr a n z + det a n x z ∧
    1 - det a n x z < 1 - det a n x y := by
  have gain := mul_pos (mul_pos n0 n0) (sub_pos.mpr decreases)
  have scaled := mul_pos a0 gain
  unfold tr det
  constructor <;> linarith only [gain, scaled]

theorem margins (a n d x y : ℝ)
    (a0 : 0 < a) (a1 : a < 1) (n0 : 0 < n) (n1 : n < 1)
    (hx : x * (1 - n) = 1 - a) (hy : y * (1 - n) = 1 - d)
    (threshold : n ^ 2 ≤ a) (mixed : a ≤ d ∧ d ≤ n ∨ n ≤ d ∧ d ≤ a) :
    HuFSCD.Margins (-(tr a n y)) (det a n x y) := by
  have nh := sub_pos.mpr n1
  have d1 : d < 1 := by rcases mixed with ⟨_, h⟩ | ⟨_, h⟩ <;> linarith
  have x0 : 0 < x := by
    apply lt_of_mul_lt_mul_right _ nh.le
    rw [zero_mul, hx]; exact sub_pos.mpr a1
  have y0 : 0 < y := by
    apply lt_of_mul_lt_mul_right _ nh.le
    rw [zero_mul, hy]; exact sub_pos.mpr d1
  have n2 := mul_pos n0 n0
  have weight := mul_pos a0 n2
  have small : a * (n * n) < 1 := by
    have h : n * n < 1 := by nlinarith only [mul_pos n0 nh, n1]
    exact lt_trans (mul_lt_of_lt_one_left n2 a1) h
  refine ⟨first_margin a n x y a0 a1 x0 y0, ?_⟩
  rcases mixed with ⟨ad, dn⟩ | ⟨nd, da⟩
  · have yx : y ≤ x := by
      apply le_of_mul_le_mul_right _ nh
      rw [hy, hx]; linarith
    have y1 : 1 ≤ y := by
      apply le_of_mul_le_mul_right _ nh
      rw [one_mul, hy]; linarith
    have x1 : x ≤ 1 + n := by
      apply le_of_mul_le_mul_right _ nh
      rw [hx]; linarith
    have diff := mul_nonneg weight.le (sub_nonneg.mpr yx)
    have gap := mul_pos weight (show 0 < 1 - (x - y) by linarith only [x1, y1, n1])
    have old := (HuReturn.no_less_than_half a n x a0 a1 n0 n1 hx threshold).1
    unfold HuReturn.factor at old
    unfold tr det
    exact ⟨by linarith only [old, diff, mul_nonneg n2.le (sub_nonneg.mpr yx)],
      by linarith only [gap, small]⟩
  · have xy : x ≤ y := by
      apply le_of_mul_le_mul_right _ nh
      rw [hy, hx]; linarith
    have y1 : y ≤ 1 := by
      apply le_of_mul_le_mul_right _ nh
      rw [one_mul, hy]; linarith
    have diff := mul_nonneg weight.le (sub_nonneg.mpr xy)
    have gap := mul_pos weight (show 0 < 1 - (y - x) by linarith only [x0, y1])
    have ta := mul_nonneg (show 0 ≤ a - n by linarith only [nd, da]) (add_pos a0 n0).le
    have ty := mul_nonneg n2.le (sub_nonneg.mpr y1)
    unfold tr det
    exact ⟨by linarith only [ta, ty, gap, small], by linarith only [diff]⟩

theorem disk (a n d x y : ℝ) (u z : ℂ)
    (a0 : 0 < a) (a1 : a < 1) (n0 : 0 < n) (n1 : n < 1)
    (hx : x * (1 - n) = 1 - a) (hy : y * (1 - n) = 1 - d)
    (threshold : n ^ 2 ≤ a) (mixed : a ≤ d ∧ d ≤ n ∨ n ≤ d ∧ d ≤ a)
    (unit : Complex.normSq u = 1)
    (root : HuFSCD.Quad (-(tr a n y)) (det a n x y) z = 0) :
    Complex.normSq (u ^ 2 * z) < 1 := by
  rw [Complex.normSq_mul, map_pow, unit, one_pow, one_mul]
  exact HuFSCD.quadratic_strict (margins a n d x y a0 a1 n0 n1 hx hy threshold mixed) root

theorem excluded (a n x y : ℝ) (z w : ℂ)
    (hs : z + w = -((-(tr a n y) : ℝ) : ℂ))
    (hp : z * w = (det a n x y : ℂ))
    (bad : 1 + tr a n y + det a n x y ≤ 0 ∨ 1 ≤ det a n x y) :
    1 ≤ Complex.normSq z ∨ 1 ≤ Complex.normSq w := by
  by_contra! h
  obtain ⟨_, hm, hd⟩ := HuFSCD.margins_of_vieta hs hp h.1 h.2
  rcases bad with hq | hr <;> linarith

theorem rotated (a n d x y : ℝ) (u z : ℂ)
    (hx : x * (1 - n) = 1 - a) (hy : y * (1 - n) = 1 - d) :
    (u ^ 2 * z - u ^ 2 * a ^ 2) * (u ^ 2 * z + u ^ 2 * y * n ^ 2) -
      (u ^ 2 * x * n ^ 2) * (-(u ^ 2 * a * d)) =
    u ^ 4 * HuFSCD.Quad (-(tr a n y)) (det a n x y) z := by
  rw [← characteristic a n d x y z hx hy]
  ring

end
end HuPrediction

#print axioms HuPrediction.split_hold
#print axioms HuPrediction.feedback_step
#print axioms HuPrediction.hold_det
#print axioms HuPrediction.characteristic
#print axioms HuPrediction.no_age
#print axioms HuPrediction.exact_L
#print axioms HuPrediction.first_margin
#print axioms HuPrediction.opposite_order
#print axioms HuPrediction.margins
#print axioms HuPrediction.disk
#print axioms HuPrediction.excluded
#print axioms HuPrediction.rotated
