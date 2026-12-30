import Std

/- Algebra of the ideal two-port. Abstract commutative rings cover the
   polynomial identities. No axiom for a paper convention or for friction. -/
open Lean.Grind
namespace SCARA

variable {R : Type} [CommRing R]

theorem work (h b₃ b₄ w₃ w₄ F T : R) :
    F * (h * (b₃ * w₃ + b₄ * w₄)) + T * (b₄ * w₄)
    = b₃ * (h * F) * w₃ + b₄ * (h * F + T) * w₄ := by grind

theorem omitCross (h b₃ b₄ w₃ w₄ F T : R) :
    F * (h * (b₃ * w₃ + b₄ * w₄)) + T * (b₄ * w₄)
      - (b₃ * (h * F) * w₃ + b₄ * T * w₄)
    = h * F * b₄ * w₄ := by grind

theorem polar (h b₃ b₄ r₃ r₄ F T : R) (a : r₃ * b₃ = 1) (b : r₄ * b₄ = 1) :
    r₃ * (b₃ * (h * F)) = h * F ∧
    r₄ * (b₄ * (h * F + T)) - r₃ * (b₃ * (h * F)) = T := by grind

theorem counterRotate (h x y : R) (a : x + y = 0) : h * (x + y) = 0 := by grind

theorem nutDrag (a r f₃ f₄ : R) :
    f₃ * (a + r) + (f₄ - f₃) * r = f₃ * a + f₄ * r := by grind

theorem jump (s half : R) :
    (s - half) - (-(s - half)) = 2 * s - 2 * half := by grind

theorem rotor (u r a b : R) :
    a * (u - r)^2 + b * r^2 = a * u^2 - 2 * a * u * r + (a + b) * r^2 := by grind

-- For x = |v| in [0,d] and negative quadratic coefficient −c,
-- B − c*d ≥ 0 and D ≥ 0 bound B − c*x + D*x² from below.
theorem polyBound [LE R] [LT R] [Std.IsLinearOrder R] [Std.LawfulOrderLT R]
    [OrderedRing R] (x d B c D : R) (h0 : 0 ≤ x) (hx : x ≤ d) (hc : 0 ≤ c)
    (hb : 0 ≤ B - c*d) (hD : 0 ≤ D) : 0 ≤ B - c*x + D*x^2 := by
  have hcx := OrderedRing.mul_nonneg hc (show 0 ≤ d - x by grind)
  have hs := OrderedRing.mul_nonneg h0 h0
  have hxx : 0 ≤ x^2 := by grind
  have hp := OrderedRing.mul_nonneg hD hxx
  grind

end SCARA

#print axioms SCARA.work
#print axioms SCARA.omitCross
#print axioms SCARA.polar
#print axioms SCARA.counterRotate
#print axioms SCARA.nutDrag
#print axioms SCARA.jump
#print axioms SCARA.rotor
#print axioms SCARA.polyBound
