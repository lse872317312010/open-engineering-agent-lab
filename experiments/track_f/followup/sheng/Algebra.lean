import Std

/-!
Exact rational statements behind the vertical-mark sensitivity analysis.
The image measurements, the size of the perturbations and the set of
candidate orders are external inputs. These lemmas do not establish IDs.
-/
namespace TrackFFollowup.Sheng

-- The separation of two pixel-derived readings changes by at most the
-- sum of their individual error bounds, in the same temperature units.
theorem separationBound (x y x' y' a b : Rat)
    (hx : x - a ≤ x' ∧ x' ≤ x + a) (hy : y - b ≤ y' ∧ y' ≤ y + b) :
    (x-y).abs - (a+b) ≤ (x'-y').abs ∧ (x'-y').abs ≤ (x-y).abs + (a+b) := by
  by_cases h : 0 ≤ x-y
  · rw [Rat.abs_of_nonneg h]
    by_cases h' : 0 ≤ x'-y'
    · rw [Rat.abs_of_nonneg h']
      grind
    · rw [Rat.abs_of_nonpos (x := x'-y') (by grind)]
      grind
  · rw [Rat.abs_of_nonpos (x := x-y) (by grind)]
    by_cases h' : 0 ≤ x'-y'
    · rw [Rat.abs_of_nonneg h']
      grind
    · rw [Rat.abs_of_nonpos (x := x'-y') (by grind)]
      grind

-- For each pair of candidate orders under a common score tolerance,
-- a gap larger than twice that tolerance preserves their ordering.
theorem robustOrder (best other perturbedBest perturbedOther tolerance : Rat)
    (hb : perturbedBest ≤ best + tolerance)
    (ho : other - tolerance ≤ perturbedOther)
    (gap : 2*tolerance < other - best) :
    perturbedBest < perturbedOther := by
  grind

-- A matched local edge removal on Eq. (4). q > 0 is heat from junction
-- to board. pj, pb include all unchanged terms. The two removed transfers
-- cancel in stored-energy units even though their temperature effects differ.
theorem reciprocalCut (h q cj cb dj db pj pb : Rat)
    (hj : cj * dj = 1) (hb : cb * db = 1) :
    cj * (h * dj * pj - h * dj * (pj - q)) = h * q ∧
    cb * (h * db * pb - h * db * (pb + q)) = -(h * q) := by
  have hj' : cj * dj * h * q = h * q := by rw [hj, Rat.one_mul]
  have hb' : cb * db * h * q = h * q := by rw [hb, Rat.one_mul]
  grind

#print axioms separationBound
#print axioms robustOrder
#print axioms reciprocalCut

end TrackFFollowup.Sheng
