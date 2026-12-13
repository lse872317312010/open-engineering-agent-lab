import Mathlib.Data.Complex.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

/-!
# Conditional derivative of a feasible one-tick return

Perturbations from two trajectories in the same affine, already latched branch.
The next second word is a constant, so its perturbation vanishes. The first
word is defined by a nominal zero-current endpoint, not a measured endpoint.
-/

namespace HuReturn
noncomputable section

def factor (a n x : ℝ) : ℝ := a ^ 2 - x * n ^ 2

def attenuation (a n : ℝ) : ℝ := a + n - a * n

/-- Express actual current with arbitrary incoming pending word p. -/
theorem two_holds (i p w g gn bn x : ℂ)
    (zero : gn * (gn * i + bn * p) + bn * w = 0) :
    g * (g * i + (x * bn) * p) + (x * bn) * w =
      (g ^ 2 - x * gn ^ 2) * i + x * bn * (g - gn) * p := by
  calc
    _ = (g ^ 2 - x * gn ^ 2) * i + x * bn * (g - gn) * p +
        x * (gn * (gn * i + bn * p) + bn * w) := by ring
    _ = _ := by rw [zero]; ring

theorem matched (i p w gn bn : ℂ)
    (zero : gn * (gn * i + bn * p) + bn * w = 0) :
    gn * (gn * i + (1 * bn) * p) + (1 * bn) * w = 0 := by
  rw [two_holds i p w gn gn bn 1 zero]
  ring

/-- The second hold has no perturbation on the next tick in this branch. -/
theorem scalar_step (a n x : ℝ) (i w u bn : ℂ)
    (zero : (u * n) * ((u * n) * i + bn * 0) + bn * w = 0) :
    (u * a) * ((u * a) * i + (x * bn) * 0) + (x * bn) * w =
      (u * u) * (factor a n x : ℂ) * i := by
  rw [two_holds i 0 w (u * a) (u * n) bn x zero]
  simp only [factor, Complex.ofReal_sub, Complex.ofReal_mul, Complex.ofReal_pow]
  ring

theorem square_ratio (u i : ℂ) (r : ℝ) (unit : Complex.normSq u = 1) :
    Complex.normSq ((u * u) * r * i) = (r * r) * Complex.normSq i := by
  simp only [Complex.normSq_mul, Complex.normSq_ofReal, unit, one_mul]

theorem hold_identity (a n x : ℝ) (hold : x * (1 - n) = 1 - a) :
    factor a n x = (1 - x) * attenuation a n := by
  have ha : a = 1 - x * (1 - n) := by linarith
  rw [ha]
  unfold factor attenuation
  ring

theorem attenuation_bounds (a n : ℝ)
    (a0 : 0 < a) (a1 : a < 1) (n1 : n < 1) :
    n < attenuation a n ∧ attenuation a n < 1 := by
  unfold attenuation
  constructor
  · nlinarith only [mul_pos a0 (sub_pos.mpr n1)]
  · nlinarith only [mul_pos (sub_pos.mpr a1) (sub_pos.mpr n1)]

theorem no_less_than_half (a n x : ℝ)
    (a0 : 0 < a) (a1 : a < 1) (n0 : 0 < n) (n1 : n < 1)
    (hold : x * (1 - n) = 1 - a) (threshold : n ^ 2 ≤ a) :
    -1 < factor a n x ∧ factor a n x < 1 := by
  have positive : 0 < x := by
    by_contra! h
    nlinarith only [a1, hold, mul_nonpos_of_nonpos_of_nonneg h (sub_pos.mpr n1).le]
  have below : x < 2 := by
    by_contra! h
    nlinarith only [hold, threshold, mul_nonneg (sub_nonneg.mpr h) (sub_pos.mpr n1).le,
      mul_pos (sub_pos.mpr n1) (sub_pos.mpr n1)]
  obtain ⟨h, h1⟩ := attenuation_bounds a n a0 a1 n1
  have h0 := lt_trans n0 h
  rw [hold_identity a n x hold]
  constructor
  · nlinarith only [h1, mul_pos (sub_pos.mpr below) h0]
  · nlinarith only [h1, mul_pos positive h0]

theorem strong_mismatch (a n x : ℝ)
    (a0 : 0 < a) (a1 : a < 1) (n0 : 98 / 100 ≤ n) (n1 : n < 1)
    (hold : x * (1 - n) = 1 - a) (gain : 12 / 5 ≤ x) :
    factor a n x < -1 := by
  obtain ⟨h, _⟩ := attenuation_bounds a n a0 a1 n1
  rw [hold_identity a n x hold]
  have pos : 0 < attenuation a n := by linarith
  nlinarith only [h, n0, mul_nonneg (sub_nonneg.mpr gain) pos.le]

/-- The physical domain has x*(1-n) < 1. The factor decreases in x. -/
theorem strict_order (a b n x y : ℝ) (n0 : 0 < n) (n1 : n < 1)
    (a0 : 0 < a) (b0 : 0 < b)
    (left : x * (1 - n) = 1 - a) (right : y * (1 - n) = 1 - b)
    (ordered : x < y) : factor b n y < factor a n x := by
  have ba : b < a := by
    nlinarith only [left, right, mul_pos (sub_pos.mpr ordered) (sub_pos.mpr n1)]
  unfold factor
  nlinarith only [mul_pos (sub_pos.mpr ba) (add_pos a0 b0),
      mul_pos (sub_pos.mpr ordered) (mul_pos n0 n0)]

theorem inside_power (r : ℝ) (left : -1 < r) (right : r < 1) : r * r < 1 := by
  nlinarith only [mul_pos (sub_pos.mpr right) (sub_pos.mpr left)]

theorem outside_power (r : ℝ) (negative : r < -1) : 1 < r * r := by
  nlinarith only [mul_pos (sub_pos.mpr negative) (show 0 < 1 - r by linarith)]


theorem repeated_gain (u i : ℂ) (r : ℝ) (unit : Complex.normSq u = 1) (k : ℕ) :
    Complex.normSq (((u * u) * r) ^ k * i) = (r * r) ^ k * Complex.normSq i := by
  simp only [Complex.normSq_mul, map_pow, Complex.normSq_ofReal, unit, one_mul]

theorem actual_gain (a n x : ℝ) (i w u bn : ℂ)
    (zero : (u * n) * ((u * n) * i + bn * 0) + bn * w = 0)
    (unit : Complex.normSq u = 1) :
    Complex.normSq ((u * a) * ((u * a) * i + (x * bn) * 0) + (x * bn) * w) =
      (factor a n x * factor a n x) * Complex.normSq i := by
  rw [scalar_step a n x i w u bn zero, square_ratio u i (factor a n x) unit]

end
end HuReturn

#print axioms HuReturn.two_holds
#print axioms HuReturn.matched
#print axioms HuReturn.scalar_step
#print axioms HuReturn.square_ratio
#print axioms HuReturn.hold_identity
#print axioms HuReturn.attenuation_bounds
#print axioms HuReturn.no_less_than_half
#print axioms HuReturn.strong_mismatch
#print axioms HuReturn.strict_order
#print axioms HuReturn.inside_power
#print axioms HuReturn.outside_power
#print axioms HuReturn.repeated_gain
#print axioms HuReturn.actual_gain
