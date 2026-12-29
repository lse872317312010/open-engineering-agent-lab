# Wróbel, Śleszycki and Majdański · supplementary audit

[DOI 10.3390/en18236113](https://doi.org/10.3390/en18236113) ·
[publisher article](https://www.mdpi.com/1996-1073/18/23/6113) ·
[Figure 4](https://mdpi-res.com/energies/energies-18-06113/article_deploy/html/images/energies-18-06113-g004.png).
Energies 18 (2025), 6113. The article is CC BY 4.0. Numerical readings and all
derivations here are independent adaptations. See also [first study](../../wrobel/source.md).
These tests were chosen **after** the earlier Table 2 mismatch. None is an
independent trial of a frozen controller on previously unseen observations.

## Ink ranges and integral balance

Figure 4 a–l. On the rendered 952 × 1000 PNG pinned in the first input, the
horizontal frames start at x = 54, 377 and 701, width 241 pixels over 1 s.
The four top rows are 44, 292, 540 and 788, each height 164. Speeds range from
0 to 1 and torques from −3 to 3 per unit. Each panel retains the largest
eight-connected component with min(R,B) − G > 80, in the frame plus two
vertical pixels at each edge. For every interior column retain the top and
bottom ink rows of the magenta ideal trace. The drive endpoint columns are
also retained for the 500 µs replay. No image interpolation or model-based
selection. `extract.py` optionally regenerates `fig4.json` from the matching PNG.

Suppose all values throughout a pixel bin lie between these two ink edges,
expanded by 0, 1 or 2 vertical pixels. Use the first study's **approximate**
load change −1.25 to +0.75 at 0.5 s, and the horizontal reference 0.5 p.u.
For each a < b in 1..240, integrate (1) over [a/241,b/241]. The end bins
contribute half their duration and interior bins their full duration. For
T times a state difference the lower endpoint must be ≤ the upper integral
and the upper endpoint ≥ the lower integral. Use complementary edges for
each subtraction. All quantities are integers after multiplying by 164×482.
Intersect the two linear inequalities for each of 28,680 windows. The
extremizing ratio chosen in floating point is checked by integer cross
multiplication against every candidate. `graph_balance.csv` identifies
the two limiting pairs and inequality sides (0 or 1). The intervals are
necessary only under the bin assumption. They ignore correlations. Aliasing,
overplotting and rasterization can violate the assumption. They neither identify
time constants nor provide confidence limits.

`graph_mae.csv` compares each Table 1 ideal entry with the average
point-to-interval minimum, midpoint absolute difference and average maximum
over those 240 interior columns. These are pixel-weighted proxies for (24).
State indices 0..3 denote w1, w2, shaft and drive. In `trace.csv` the half
bin on each side of a center-to-center step holds that column's midpoint drive
and load. The native direct-shaft OEAL joint_rhs and rk4 use five substeps per
half bin, at most 500 µs each. The first branch restarts from each left center
and is checked against the analytic forced oscillator within 1e−8 p.u.
A second branch runs uninterrupted from the first center. Its accumulated drift
quantifies one risk of interpreting visible line midpoints as drive samples.

## Native plant, timing and constraints

The one-second experiment in `native.csv` starts each of the three tests at
the published plant and bank states (§6). The only published time constants
are the separate stand values, reused here conditionally. The states are in
the order drive speed, load speed, shaft torque, load torque. The two speeds
and torques are per unit. Native rotor state uses radians and rad/s. See the
first study for the SI transformation. For k = 0..1999 log the **old** plant,
analytic counterpart and three observer states at k/2000 seconds, then apply
the nearest drive column, ties to the right. Clip the ink midpoint to the
published test-specific drive limit and retain the unclipped midpoint too.
The resisting load changes before recording tick 1000. The actual limit flags
apply to the old plant, independently of any constraint imposed on predictions.
Terminal plant values at 1 s are separate.

Update the native plant by RK4 and all three independent generated OEAL
Eq. (11) observers by simultaneous Euler. They receive the same measured
drive speed and current drive command. Compare all native samples with the
piecewise analytic solution (3e−7 p.u.) and every bank update with the
independent dual Ackermann realization (1e−10 p.u.). A fourth, classic
observer uses the previous drive command with the same current measured speed.
At tick zero it uses the first command. The stale comparison evaluates the
old load estimate against the old imposed load. These are actuator-replay
experiments using the ideal plot, **not** the classic or fused plot input.
A constraint crossing in this reconstruction says nothing conclusive about a
crossing in the original experiment.

For each k = 0..1997, apply (2)–(5) conditionally to the two recorded drive
moves k and k+1, holding the second for the third step. Use Euler at 500 µs,
constant estimated load and bounded outputs w1,w2,ms. No load preview.
`constraint_windows.csv` has separate rows for indices 0..2 and 0..3
(including the terminal state). The reported margins are minima across the
whole window of limit minus absolute value, for prediction starting at the
actual state, lower initial bank, classic observer and upper initial bank.
They are distinct from the actual plant-limit flags.

All three estimators share gain and input, so their midpoint identity persists.
Every nonnegative normalized fusion is on the line x(m) = x(0) + m (x(3) −
x(−3))/6, −3 ≤ m ≤ 3. Affine prediction preserves this identity. Intersect
every speed and shaft inequality using the **same m** for the whole window.
A reversed interval [3,−3] plus flag 0 means empty. The witness relaxes (20)
to arbitrary convex weights. It tests feasibility for the recorded moves only.
The initial tests with a 1.5 shaft limit require |m| ≤ 1.5 at k=0.

`horizon.csv` gives input-affine base, two coefficients, and projected extrema
over the drive box before applying output constraints. Method indices 0,1,2
mean Euler, analytic zero-order hold and native RK4. Verify all four corners.
With Euler the first absolute drive move changes w2 only at step 3 with gain
h³/(T1 T2 Tc), and the second has zero effect throughout this horizon.
A continuous hold already has a nonzero second-move effect by step 3.
The article specifies N=3, Nc=2 and a simulation clock. The predictor clock,
C, Q, R, hold, terminal details, fusion and initial zero-cost policy remain
unconfirmed. Section 3 discusses online optimization while §6 uses an explicit
controller. The separate tuning index (23) cannot supply these missing inputs.

## Table arithmetic

Tables 1–2 and (24)–(27). Decimal tokens keep trailing zeros. For positive
numerator interval [a,b], printed percentage interval [p,q] and denominator
d > 0, a compatible numerator exists exactly when 100a/q ≤ d ≤ 100b/p.
Intersect with the printed denominator and, in Table 1, with both numerator
conditions for **one** ideal d per row. Use closed nearest rounding intervals
and separately closed truncation intervals. Ties are inclusive. Each feasible
row has a constructive rational witness, never reused as an input.
`table_ratios.csv` indexes w1,w2,ms,me,mL as 0..4. Numerator 0 is single
and 1 is multi. The ω2 line of Table 2 gives at most 100×9950/4695 %
under nearest rounding, below the printed lower edge 212.05 %. Truncation
permits that line. No claim is made about the authors' display convention.

## Conditional time-constant-independent test

The next test removes **all** stand time constants from the exclusion.
Assume exact matching of plant and observers in (1),(11)–(18), simultaneous
old-state forward Euler at 500 µs, ideal sensing, identical actual and observed
drive within each run, no reset, adaptation or feedback into the bank, and
nonnegative normalized fusion. Drives may differ between runs. Assume a common
external load, unchanged before tick b and completely arbitrary thereafter.
In particular the magnitude or shape of the second-half load is unnecessary.
The time constants may be any fixed positive numbers, common between the runs.
Time variation, as suggested by the t arguments in (13), falls outside the proof.
The summation in (22) is read as a shared normalizer in accordance with (21).
Nonnegative unit-sum weights are an assumption, including at zero cost.
A real simulator with noise, a different update order or a different input
path can fall outside these assumptions. This test is separate from the
native RK4 experiment above.

Write the true-minus-estimated errors as e1,e2,S,L. Put P = T2 Tc, Y = T1 e1,
Z = T2 e2, V = −(Y+Z)/P, K = 4ap, D = (4a²+2)p², G = Kp². For the Euler
right-hand sides, cancelling the drive and substituting the gains gives

    Y' = −K Y − S
    S' = D Y + V
    V' = G Y + L/P
    L' = P p⁴ Y

Add the imposed load change directly to L at the tick boundary. Pick a
positive comparison constant P0, here .203×.0026 s² from the stand, and use
coordinates Y,S,V,(P0/P)L. Their homogeneous one-step matrix F is identical
for every P. Let columns s and l of Fᵏ act on the S and scaled-L bases.
For the initial torque pair S=L=1 at zero speeds the following endpoints
give convex interpolations at each k.

* For P ≤ P0, unscaled load u(P) = l₄ + (P/P0)s₄ lies between
  u0 = l₄ and u1 = l₄+s₄.
* For P ≥ P0 put r = P0/P. The shaft response v(P) = s₂ + r l₂
  lies between v∞ = s₂ and v1 = s₂+l₂. Scaled load r u(P) lies between
  u∞ = s₄ and u1. Subscripts of the columns here are one-based.

Let A(f) be the sum of absolute values over all n recorded ticks divided
by n. Let B(f) use only ticks ≥ b, with **the same divisor n**. The classic
initial pair error has magnitude 1.25. The bank errors are 1.75, −1.25,
−4.25, at most 3 away from classic. Every bank member shares the same
forced error. Let C, M denote classic and multi load MAE and X the classic
shaft MAE.

For P ≤ P0, prior to b the reduction cannot exceed the classic absolute
error. Starting at b it cannot exceed 3|u(P)| by the triangle inequality.
Thus C−M ≤ max over u0,u1 of 1.25 A(u) + 1.75 B(u).
At b=1000 and k=0..1999 this is at most 0.05178144595514225 p.u.
Nearest-rounded Table 2 requires at least 0.062.

For P ≥ P0 the forced shaft trajectory is the convolution of the scaled
forced load with the strictly causal kernel (h/P0)(F₃ᵏ)₂₃ at lag k+1.
F₃ is the leading three-by-three block. This follows by driving the first
three equations by the fourth state with zero initial forced coordinates.
Summing the absolute convolution bounds over the window gives a factor g
equal to the sum of the first n−1 absolute kernel taps. Before b all forced
terms vanish. The scaled forced load's absolute sum divided by n is at most
r M + 4.25 B(r u(P)), by the bank radius. Therefore X is bounded by the
larger endpoint

    1.25 A(v∞) + g 4.25 B(u∞)
    1.25 A(v1) + g (M + 4.25 B(u1)).

With M ≤ 0.0485 and the same window the larger value is below 0.029931,
while Table 2 requires X ≥ 0.03205. This is a **joint** conditional
incompatibility of three entries. Relaxing all three MAEs by the same ε
relaxes the small-P comparison by 2ε and the two large-P comparisons by
ε and (1+g)ε respectively. The smallest resulting gap bound is recorded
in `bounds.json`. It concerns differences in MAEs, not sensor noise.

`kernels.csv` stores signed integer enclosures at scale 10¹³ for u0,u1,u∞,
v∞,v1,l₂ and the convolution taps. Every power uses integer numerators and
an exact common denominator, rounded outward once. A separate unscaled
Ackermann power sequence at the split and a numerical convolution recheck
all kernels. `release.csv` varies b through 1000 with samples 0..1999,
1..2000 or 0..2000 and both printing conventions. Each upper bound is
nonincreasing in b. The first sufficient b is an artifact of this inequality,
not an estimate of the true onset. All six exclude a joint match when the
first possible load change is tick 123 or later within the tested range.
The six Lean lemmas cover normalized update identities, endpoints, scalar
convexity, the last bound rearrangement, bank interpolation and the ω2
ratio. Model correspondence, trajectory sums, convolution and the graph
readings remain outside the formal proof.
