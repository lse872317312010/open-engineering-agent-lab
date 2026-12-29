import Std

/-!
Parameter-count audit for Kirchgässner et al., Eqs. (8)–(9), Tables 2–3 and §3.3.
The theorems condition on two separate dense heads, nine inputs, affine biases,
four inverse capacities, and one to three affine maps per head. They do not
establish which model was fitted. All widths encoded by Shape are positive.
-/
namespace TrackFFollowup.Thermal

inductive Shape where
  | direct
  | one (a : Nat)
  | two (a b : Nat)

open Shape

-- Each stored width a represents a+1. Dense output width o is literal.
def count (o : Nat) : Shape → Nat
  | direct => 10 * o
  | one a => 10 * (a+1) + (a+2) * o
  | two a b => 10 * (a+1) + (a+2) * (b+1) + (b+2) * o

def size (edges : Nat) (loss cond : Shape) : Nat :=
  count 4 loss + count edges cond + 4

theorem minima (g : Nat) :
    (size g (one 0) (one 0) = 60 ↔ g = 14) ∧
    (size g (one 0) (one 0) = 50 ↔ g = 9) := by
  simp only [size, count]
  omega

-- Replacing just the last conductance width can never explain Table 3.
theorem hpo (g : Nat) :
    size g (two 108 2) (two 1 1) = 1466 + 3*g ∧
    size g (two 108 2) (two 1 1) ≠ 1525 := by
  simp only [size, count]
  omega

theorem compactActive (p g : Shape) :
    size 14 p g = 64 ↔ (p = two 0 0 ∧ g = two 0 0) := by
  rcases p with _ | a | ⟨(_ | a), (_ | b)⟩ <;>
    rcases g with _ | c | ⟨(_ | c), (_ | d)⟩ <;>
    simp [size, count, Nat.add_mul, Nat.mul_add] <;> omega

theorem compactUpperTriangle (p g : Shape) :
    size 15 p g = 64 ↔
      ((p = two 0 0 ∧ g = one 0) ∨ (p = one 0 ∧ g = two 0 0)) := by
  rcases p with _ | a | ⟨(_ | a), (_ | b)⟩ <;>
    rcases g with _ | c | ⟨(_ | c), (_ | d)⟩ <;>
    simp [size, count, Nat.add_mul, Nat.mul_add] <;> omega

theorem compactPruned (p g : Shape) :
    size 9 p g = 64 ↔
      ((p = one 1 ∨ p = two 0 2) ∧ g = one 0) := by
  rcases p with _ | a | ⟨(_ | a), (_ | b)⟩ <;>
    rcases g with _ | c | ⟨(_ | c), (_ | d)⟩ <;>
    simp [size, count, Nat.add_mul, Nat.mul_add] <;> omega

end TrackFFollowup.Thermal

#print axioms TrackFFollowup.Thermal.minima
#print axioms TrackFFollowup.Thermal.hpo
#print axioms TrackFFollowup.Thermal.compactActive
#print axioms TrackFFollowup.Thermal.compactUpperTriangle
#print axioms TrackFFollowup.Thermal.compactPruned
