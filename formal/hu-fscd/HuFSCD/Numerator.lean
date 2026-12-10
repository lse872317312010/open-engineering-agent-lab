import Mathlib.Tactic.NormNum
import Mathlib.Tactic.Ring

namespace HuFSCD

variable {R : Type*} [CommRing R]

-- (a, b) represents the dq matrix [[a, -b], [b, a]].
def addP (a b : R × R) : R × R := (a.1 + b.1, a.2 + b.2)
def mulP (a b : R × R) : R × R :=
  (a.1 * b.1 - a.2 * b.2, a.1 * b.2 + a.2 * b.1)
def conjP (a : R × R) : R × R := (a.1, -a.2)
def scaleP (x : R) (a : R × R) : R × R := (x * a.1, x * a.2)
def normSq (a : R × R) : R := a.1 ^ 2 + a.2 ^ 2

def traceP (a : R × R) : R := 2 * a.1

theorem cross_eq_trace (a b : R × R) :
    addP (mulP (conjP a) b) (mulP (conjP b) a) =
      (traceP (mulP (conjP a) b), 0) := by
  apply Prod.ext <;> dsimp [addP, mulP, conjP, traceP] <;> ring

-- t is the delay variable z⁻¹, not the physical dq rotation unit.
def firstPath (a b : R × R) (x t : R) : R × R :=
  addP (scaleP x (conjP a)) (scaleP t (addP (scaleP (1 - x) (conjP a)) (conjP b)))

def secondPath (a b : R × R) (y t : R) : R × R :=
  addP (addP (conjP a) (scaleP y (conjP b))) (scaleP t (scaleP (1 - y) (conjP b)))

def numerator (a b : R × R) (x y t : R) : R × R :=
  addP (mulP a (firstPath a b x t)) (scaleP t (mulP b (secondPath a b y t)))

theorem numerator_eq (a b : R × R) (x y t : R) :
    numerator a b x y t =
      (x * normSq a +
        ((1 - x) * normSq a + y * normSq b + 2 * (a.1 * b.1 + a.2 * b.2)) * t +
        ((1 - y) * normSq b) * t ^ 2, 0) := by
  apply Prod.ext <;>
    dsimp [numerator, firstPath, secondPath, addP, mulP, conjP, scaleP, normSq] <;> ring

theorem numerator_at_one (a b : R × R) (x y : R) :
    numerator a b x y 1 = (normSq (addP a b), 0) := by
  rw [numerator_eq]
  apply Prod.ext <;> dsimp [normSq, addP] <;> ring

theorem numerator_dual (a b : R × R) (x t : R) :
    numerator a b x 1 t =
      (x * normSq a +
        ((1 - x) * normSq a + normSq b + 2 * (a.1 * b.1 + a.2 * b.2)) * t, 0) := by
  rw [numerator_eq]
  simp

theorem fixture_single (t : ℤ) :
    numerator ((2 : ℤ), 3) (-1, 4) 1 0 t = (13 + 20 * t + 17 * t ^ 2, 0) := by
  rw [numerator_eq]
  norm_num [normSq]

theorem fixture_dual (t : ℤ) :
    numerator ((2 : ℤ), 3) (-1, 4) 2 1 t = (26 + 24 * t, 0) := by
  rw [numerator_dual]
  norm_num [normSq]

-- Deleting the second path's leading t is invisible at DC but wrong off DC.
def missingDelay (a b : R × R) (x y t : R) : R × R :=
  addP (mulP a (firstPath a b x t)) (mulP b (secondPath a b y t))

theorem fixture_missing_delay_at_one :
    missingDelay ((2 : ℤ), 3) (-1, 4) 2 1 1 = (50, 0) := by
  norm_num [missingDelay, firstPath, secondPath, addP, mulP, conjP, scaleP]

theorem fixture_missing_delay_at_zero :
    missingDelay ((2 : ℤ), 3) (-1, 4) 2 1 0 = (53, 11) := by
  norm_num [missingDelay, firstPath, secondPath, addP, mulP, conjP, scaleP]

theorem fixture_singular : normSq (addP ((2 : ℤ), 3) (-2, -3)) = 0 := by
  norm_num [normSq, addP]

theorem fixture_trace_readings :
    traceP (mulP (conjP ((2 : ℤ), 3)) (-1, 4)) = 20 ∧
      2 * traceP (mulP ((2 : ℤ), 3) (-1, 4)) = -56 := by
  norm_num [traceP, mulP, conjP]

end HuFSCD
