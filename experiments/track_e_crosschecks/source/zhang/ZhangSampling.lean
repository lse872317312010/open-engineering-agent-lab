/- 10.3390/machines13070573. Exact checks for the supplemental
   analysis. Real-time implementation, interval algorithms, Taylor
   theorems and the experimental interpretation remain separate. -/
import Std

open Lean.Grind
namespace ZhangSampling
variable {R : Type} [CommRing R]

-- Laplace domain in tau, with e1=eL=1 and both initial derivatives zero.
-- Input e0=0 (IP) or (s+1)*e0=1 (IPF). 1-s*e is the unit-step
-- transfer function from the normalized reference to a speed output.
theorem cascade (s a b e0 e1 eL eM q : R)
    (first : (s^2+2*a*s+1)*e1 = e0+s+2*a)
    (second : (s^2+2*b*s+1)*eL = e1+s+2*b)
    (kinematic : eM = eL+q^2*(s^2*eL-s)) :
    (s^2+2*a*s+1)*(s^2+2*b*s+1)*(1-s*eL) = 1-s*e0 ∧
    1-s*eM = (1+q^2*s^2)*(1-s*eL) := by
  constructor
  · calc
      _ = (s^2+2*a*s+1)*((s^2+2*b*s+1)-s*((s^2+2*b*s+1)*eL)) := by grind
      _ = (s^2+2*a*s+1)-s*((s^2+2*a*s+1)*e1) := by rw [second]; grind
      _ = 1-s*e0 := by rw [first]; grind
  · rw [kinematic]
    grind

-- Lossless joint over a held-torque interval. The two right sides drive
-- the ballistic and oscillatory coordinates of the independent check.
theorem coordinates (jm jl am al k twist hold : R)
    (motor : jm*am = hold-k*twist)
    (load : jl*al = k*twist) :
    jm*am+jl*al = hold ∧
    jm*jl*(am-al) = jl*hold-k*(jm+jl)*twist := by
  constructor
  · rw [motor, load]; grind
  · calc
      _ = jl*(jm*am)-jm*(jl*al) := by grind
      _ = jl*hold-k*(jm+jl)*twist := by rw [motor,load]; grind

-- Inductive step for the sum of the integral update with backward-angle
-- readings, exact or quantized. z is the pre-update integral torque.
theorem telescope (h r ki z initial t w prev now : R)
    (old : z = ki*(t*r-(prev-initial))) (measurement : h*w = now-prev) :
    z+h*ki*(r-w) = ki*((t+h)*r-(now-initial)) := by
  calc
    _ = z+ki*(h*r-h*w) := by grind
    _ = _ := by rw [measurement, old]; grind

-- Scalar term of the integer midpoint-radius matrix product. Rescaling
-- rounds the center downward and accounts separately for the remainder.
theorem productRadius (x y m n : Int) (r s : Nat)
    (left : (x-m).natAbs ≤ r) (right : (y-n).natAbs ≤ s) :
    (x*y-m*n).natAbs ≤ m.natAbs*s+r*(n.natAbs+s) := by
  have hy : y.natAbs ≤ n.natAbs+s := by
    have triangle := Int.natAbs_add_le (y-n) n
    rw [Int.sub_add_cancel] at triangle
    omega
  have factor : x*y-m*n = m*(y-n)+(x-m)*y := by grind
  rw [factor]
  exact Nat.le_trans (Int.natAbs_add_le _ _) (by
    rw [Int.natAbs_mul,Int.natAbs_mul]
    exact Nat.add_le_add (Nat.mul_le_mul_left _ right) (Nat.mul_le_mul left hy))

-- The scalar remainder used in powers(). The exp(u)<2 premise for
-- u<=5/128 follows independently from a geometric majorant.
theorem taylorUnits :
    2*(5:Nat)^13*2^60 < 128^13*6227020800 := by decide

-- Consequence of the computed bounds, conditional on common time scaling
-- across IP and IPF. At R=1 allow any reported channel of the two families.
-- At .73 and .56 use joint settling of both channels. Permit ±0.5 ms.
theorem scaleConflict {K : Type} [CommRing K] [LE K] [LT K] [Std.IsLinearOrder K]
    [Std.LawfulOrderLT K] [OrderedRing K] (c : K) :
    ¬ (2*75*c ≥ 299 ∧ 2*37*c ≤ 115) ∧
    ¬ (2*93*c ≥ 309 ∧ 2*41*c ≤ 125) ∧
    ¬ (2*115*c ≥ 319 ∧ 2*46*c ≤ 127) := by
  grind

end ZhangSampling
#print axioms ZhangSampling.cascade
#print axioms ZhangSampling.coordinates
#print axioms ZhangSampling.telescope
#print axioms ZhangSampling.productRadius
#print axioms ZhangSampling.taylorUnits
#print axioms ZhangSampling.scaleConflict
