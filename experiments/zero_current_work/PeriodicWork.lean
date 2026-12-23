/-
  Equal-step Hermite integration in exact arithmetic. All areas are scaled by 12.
  Lean 4.29.0, standard library. No assumptions about the computed torques.
-/
import Std

namespace PeriodicWork

structure Knot (R : Type) where
  torque : R
  slope : R

variable {R : Type} [Lean.Grind.CommRing R]

/-- For the Hermite cubic written in u ∈ [0,1], integrate its four monomials.
    The multiplied weights are 12, 6, 4, 3. Slopes use the original angle. -/
def cubic12 (h : R) (a b : Knot R) : R :=
  let c0 := a.torque
  let c1 := h * a.slope
  let c2 := 3 * (b.torque - a.torque) - h * (2 * a.slope + b.slope)
  let c3 := 2 * (a.torque - b.torque) + h * (a.slope + b.slope)
  h * (12 * c0 + 6 * c1 + 4 * c2 + 3 * c3)

def trapezoid12 (h : R) (a b : Knot R) : R :=
  6 * h * (a.torque + b.torque)

theorem segment (h : R) (a b : Knot R) :
    cubic12 h a b = trapezoid12 h a b + h * h * (a.slope - b.slope) := by
  unfold cubic12 trapezoid12
  grind

/-- The two ends are separate from the list of interior knots. -/
def along (cost : Knot R → Knot R → R) (a b : Knot R) : List (Knot R) → R
  | [] => cost a b
  | p :: rest => cost a p + along cost p b rest

theorem telescope (h : R) (a b : Knot R) (xs : List (Knot R)) :
    along (cubic12 h) a b xs =
      along (trapezoid12 h) a b xs + h * h * (a.slope - b.slope) := by
  induction xs generalizing a with
  | nil => exact segment h a b
  | cons p rest ih =>
    rw [along, along, ih p, segment]
    grind

theorem equalEndSlopes (h : R) (a b : Knot R) (xs : List (Knot R))
    (periodic : a.slope = b.slope) :
    along (cubic12 h) a b xs = along (trapezoid12 h) a b xs := by
  rw [telescope, periodic]
  grind

theorem shiftEndpoints (h : R) (a b c d : Knot R) (xs : List (Knot R)) :
    along (trapezoid12 h) a b xs + 6 * h * (c.torque + d.torque) =
      along (trapezoid12 h) c d xs + 6 * h * (a.torque + b.torque) := by
  induction xs generalizing a c with
  | nil =>
    simp only [along, trapezoid12]
    grind
  | cons p rest ih =>
    have step := ih p p
    rw [along, along]
    unfold trapezoid12 at *
    grind

/-- A common endpoint torque equal to the arithmetic mean preserves full-period work. -/
theorem averagedPeriodicWork (h : R) (a b seam : Knot R) (xs : List (Knot R))
    (averaged : seam.torque + seam.torque = a.torque + b.torque) :
    along (cubic12 h) seam seam xs = along (trapezoid12 h) a b xs := by
  rw [equalEndSlopes h seam seam xs rfl]
  have same := shiftEndpoints h a b seam seam xs
  rw [averaged] at same
  grind

#print axioms segment
#print axioms telescope
#print axioms equalEndSlopes
#print axioms shiftEndpoints
#print axioms averagedPeriodicWork
end PeriodicWork
