import HuFSCD.Delay

/-!
# Fixed sampling age, on-time commands

The extra state is the sample y. At the next tick it was acquired
at a fixed point in the second hold, with propagation coefficients f, C.
The first and second holds have identical full-step coefficients g, A.
-/

namespace HuFSCD
noncomputable section

open Matrix

def sampledTick (g Q A c d e K f C : ℂ) : Matrix (Fin 5) (Fin 5) ℂ :=
  !![g ^ 2, A * (c + d), -(A * c * K * Q), g * A, -(A * c * K);
     0, 1, -(K * Q), 0, -K;
     0, 0, 0, 0, -1;
     0, e, -(e * K * Q), 0, -(e * K);
     f * g, C * (c + d), -(C * c * K * Q), f * A, -(C * c * K)]

theorem sampled_tick_eq (g Q A c d e K f C i m x w y : ℂ) :
    let next := m - K * (y + Q * x)
    let half := g * i + A * w
    let first := c * next + d * m
    (sampledTick g Q A c d e K f C) *ᵥ ![i, m, x, w, y] =
      ![g * half + A * first, next, -y, e * next, f * half + C * first] := by
  dsimp only
  funext j
  refine Fin.cases ?_ (fun j => ?_) j
  · simp [sampledTick, mulVec, dotProduct, Fin.sum_univ_succ]
    ring
  refine Fin.cases ?_ (fun j => ?_) j
  · simp [sampledTick, mulVec, dotProduct, Fin.sum_univ_succ]
    ring
  refine Fin.cases ?_ (fun j => ?_) j
  · simp [sampledTick, mulVec, dotProduct, Fin.sum_univ_succ]
  refine Fin.cases ?_ (fun j => ?_) j
  · simp [sampledTick, mulVec, dotProduct, Fin.sum_univ_succ]
    ring
  rw [Fin.eq_zero j]
  simp [sampledTick, mulVec, dotProduct, Fin.sum_univ_succ]
  ring

def sampleDet (g Q A c d e K f C z : ℂ) : ℂ :=
  (z • (1 : Matrix (Fin 5) (Fin 5) ℂ) - sampledTick g Q A c d e K f C).det

def samplePath (g A c d e f C z : ℂ) : ℂ :=
  f * g * (A * c * z + A * d + g * A * e) + (z - g ^ 2) * (f * A * e + C * (c * z + d))

set_option maxHeartbeats 4000000 in
theorem sample_det (g Q A c d e K f C z : ℂ) :
    sampleDet g Q A c d e K f C z =
    z * (z ^ 2 * (z - g ^ 2) * (z - 1) + K * (z - Q) * samplePath g A c d e f C z) := by
  unfold sampleDet samplePath
  rw [Matrix.det_succ_row _ 2, Fin.sum_univ_succ, Fin.sum_univ_four]
  simp [Matrix.det_succ_row_zero (n := 3), Fin.sum_univ_four, Matrix.det_fin_three,
    Matrix.one_apply, sampledTick,
    show (1 : Fin 4).succAbove 2 = 3 from rfl,
    show (2 : Fin 4).succAbove 1 = 1 from rfl,
    show (2 : Fin 4).succAbove 2 = 3 from rfl,
    show (3 : Fin 4).succAbove 1 = 1 from rfl,
    show (3 : Fin 4).succAbove 2 = 2 from rfl,
    show (2 : Fin 3).succ = 3 from rfl,
    show (2 : Fin 4).succ = 3 from rfl,
    show (3 : Fin 4).succ = 4 from rfl,
    show (2 : Fin 5).succAbove 1 = 1 from rfl,
    show (2 : Fin 5).succAbove 2 = 3 from rfl,
    show (2 : Fin 5).succAbove 3 = 4 from rfl,
    show (4 : Fin 5).succAbove 1 = 1 from rfl,
    show (4 : Fin 5).succAbove 2 = 2 from rfl,
    show (4 : Fin 5).succAbove 3 = 3 from rfl]
  ring

theorem current_sample_det (g Q A c d e K z : ℂ) :
    sampleDet g Q A c d e K g A z = z * pencil (g ^ 2) Q A (g * A) c d e K z := by
  rw [sample_det, delayed_det]
  unfold samplePath
  ring

theorem half_old_det (g Q A c d e K z : ℂ) :
    sampleDet g Q A c d e K 1 0 z =
      z * (z ^ 2 * (z - g ^ 2) * (z - 1) +
        K * (z - Q) * A * ((g * c + e) * z + g * d)) := by
  rw [sample_det]
  unfold samplePath
  ring

theorem matched_sample_det (g A c d e K f C z : ℂ) :
    sampleDet g (g ^ 2) A c d e K f C z =
      z * (z - g ^ 2) * (z ^ 2 * (z - 1) + K * samplePath g A c d e f C z) := by
  rw [sample_det]
  ring

end
end HuFSCD
