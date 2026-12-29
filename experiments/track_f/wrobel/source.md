# Wróbel, Śleszycki & Majdański, Energies 18 (2025) 6113

DOI [10.3390/en18236113](https://doi.org/10.3390/en18236113).
[Publisher HTML](https://www.mdpi.com/1996-1073/18/23/6113), 22 Nov 2025, CC BY 4.0.
This is an independent transcription and derivation. No author code or raw samples.

## State and clock

Eq. (1), (12–13) in state order w1, w2, ms, mL. The first two are drive and
load speeds, the others shaft and resisting load torques. All are per unit.
The drive torque me is positive in the w1 direction. In seconds,
T1 w1' = me - ms, T2 w2' = ms - mL, Tc ms' = w1 - w2. Load is constant between jumps.
Eq. (11a) uses innovation w1_measured - w1_hat. Read (11b) as estimated output
C xhat with C = [1,0,0,0] per (13) and Fig. 3. The injection in (14) is a column.
Eq. (14–18) in state order gives K = [q1/T1, q3/T2, q2/Tc, q4] per second.
Eq. (15) q1 = 4 a p T1.
Eq. (16) q2 = T1/T2 + 1 - T1 Tc (4 a^2 + 2) p^2.
Eq. (17) q3 = 4 a p T1 (Tc T2 p^2 - 1).
Eq. (18) q4 = -T1 T2 Tc p^4.
Section 6 gives forward Euler (ode1), 500 microseconds. We evaluate all observer
right-hand sides from the old state, then commit simultaneously.
Observer drive update uses (me - ms + q1 innovation)/T1.
Observer load speed update uses (ms - mL + q3 innovation)/T2.
Observer shaft update uses (w1 - w2 + q2 innovation)/Tc.
Observer load torque update uses q4 innovation.
Derived error mode subtracts the same-clock observer from (1) with matched
parameters and identical me. For e = true - estimate the me terms cancel.
Use innovation -e1, me = 0 in these homogeneous equations, adding the actual
load change to eL at the right boundary. This identity needs no MPC commands.
Error drive next = e1 + h (-es + q1 innovation)/T1.
Error load speed next = e2 + h (es - eL + q3 innovation)/T2.
Error shaft next = es + h (e1 - e2 + q2 innovation)/Tc.
Error load torque next = eL + h q4 innovation + jump.

## Two layers and prediction boundary

Eqs. (19–22) combine three estimates with common positive denominator sum.
Interpret the upper limit in (22) as all three per (21). For positive costs
D_i = gamma integral |innovation_i| dt - beta Delta_i, use normalized D_i^(-M).
The public text does not fix gamma, M, beta, the exact window or the zero guard.
The test of this port uses the reciprocal limit (M=1, beta=0, common scale
cancels), a clearly synthetic component case. At zero costs we emit no estimate.
Section 6 specifies a=.7, p=120 /s, prediction/control horizons 3/2, starting
plant [0,0,-1.25,-1.25], zero classic state, and the bank torque pairs
(-3,-3), (0,0), (3,3) with zero speeds. Speed bounds are ±1.5. Tests 1–3
use (drive,shaft) torque bounds (3,3), (3,1.5), (1.5,1.5) symmetrically.
Fig. 4g suggests a load step near .5 s, from -1.25 to about +.75, over 1 s.
The plotted step and its boundary convention are a reading, not a raw schedule.
Table 2 reports Eq. (26) mean absolute estimation errors over test 1.
Treat each printed number as its last-place rounding interval, without fitting.
Report differences even on failure. Fig. 5 includes fluctuations absent here.

Section 6's separate stand has T1=T2=.203 s and Tc=.0026 s, two equal inertias
.0044 kg m², rated 1450 rpm (Table 3). The corresponding alternate simulation
uses p=75 /s, a=.7, N/Nc=10/2, zero plant, classic torque pair (1.5,1.5),
bank pairs (-1.5,-1.5), (1.5,1.5), (2,2). We use the stand constants for
both conditional replays. Their applicability to Fig. 4 is unconfirmed.
For OEAL joint_rhs set ratio 1, no friction, damping or transmission error as in
(1). Choose speed base W = 1450·2π/60 rad/s, torque base U = J W/T1 in N m,
stiffness U/(W Tc) in N m/rad and twist ms U/stiffness. These are derived bases.

Eqs. (2–5) leave Q, R, prediction clock, hold details and explicit controller
regions unbound. Section 3 describes online optimization, section 6 says explicit.
No claim of recovering MPC or optimality. The short forecast probe uses OEAL RK4,
constant load, both signed command limits and zero for each of two moves, holding
the second thereafter. Compare predicted speeds and shaft torques with the analytic
solution of (1). Report limit witnesses for k=0..N-1 separately from terminal k=N.

## Checks fixed before implementation

* The polynomial of A-KC should be (s²+2ap s+p²)². Check the scaled identity
  exactly, the two discrete pole radii below one, and a gain-swap negative control.
* Compare every generated state with an independently assembled matrix recurrence
  and all impulse samples with powers of I+h(A-KC), absolute tolerance 1e-10 p.u.
* Compare normalized OEAL joint_rhs with (1) to 1e-11 /s, the 100 ms native RK4
  free response to the analytic forced oscillator to 1e-7 p.u., the 3-interval
  probes to 1e-8 p.u. Check the same held input with two half steps.
* Validate normalized weight sum and direct reciprocal combination to 1e-12,
  and reject unknown, zero or negative denominators and inconsistent clocks.
* Separately report the Table 2 comparison. No scores are claimed for the
  unreported fusion settings, noise, controller or experimental test stand.

## Additional graphical diagnostic

The [publisher Fig. 5](https://mdpi-res.com/energies/energies-18-06113/article_deploy/html/images/energies-18-06113-g005.png)
shows single-observer errors in green. The additional check below was chosen after
looking at the conditional replay. It carries no acceptance threshold. In the
1000×748 rendered PNG (hash in input.json), with zero-based pixel coordinates,
select G − max(R,B) > 80 in each panel from the left axis up to but excluding
left + round(0.06 × width). Take the minimum and maximum row of visible green.
The source window is approximately 0–60 ms. Compare the extrema with the replay
mapped back to pixel rows. Pixel edges are affected by line thickness, overlap,
noise and scaling. Their agreement cannot override the Table 2 discrepancies.

## Post-hoc conditional bounds on Table 2

The [publisher Fig. 4g](https://mdpi-res.com/energies/energies-18-06113/article_deploy/html/images/energies-18-06113-g004.png)
renders with a 241 × 164 px frame over 1 s and ±3 p.u. The red step near column
175 has rows about 656 and 602. With zero near row 622 these correspond to
−1.24 and +0.73 p.u. The replay uses the printed initial −1.25 and an approximate
+0.75. This reading has limited resolution. The second bound below does not use
the size or shape of the second-half load change.

A diagnostic proposed **after** the primary mismatch asks whether any nonnegative
normalized fusion (19–22) can fit the two load MAEs under these assumptions.
Take 2000 samples, matched models, simultaneous 500 µs forward Euler, ideal speed
sensing, the same actual and observed drive command within each run, the stated
initial bank and **no resets, adaptation of gains, or feedback into bank states**.
Use the same external load for the classic and bank comparisons. Let F be the
one-step error matrix I+h(A−KC), L select its fourth component, and

- u[k] = L Fᵏ (0,0,1,1)ᵀ for an initial torque pair,
- v[k] = L Fᵏ (0,0,0,1)ᵀ for a unit load jump.

Observer i has signed load error d[k] + cᵢu[k], with c = (1.75, −1.25, −4.25)
and d the shared forced error. Any convex fusion has magnitude at least
|d[k]| − 4.25|u[k]|. For a single jump A at sample b = 1000, its full-window
MAE is at least (|A| Σ₀⁹⁹⁹ |v| − 4.25 Σ₁₀₀₀¹⁹⁹⁹ |u|) / 2000. Earlier absolute
errors can only add to this bound. For A = 2, the certified lower value is
0.053025009921217 p.u. The Table 2 two-layer entry 0.048 gives a rounding
upper limit of 0.0485. With the other assumptions fixed, a necessary condition
for this entry is |A| ≤ 1.829326 p.u.

For **any common load from sample b onward**, even one with many transitions,
the early MAE reduction cannot exceed the classic observer's own early absolute
errors. From b onward every convex combination differs from the classic error
by at most 3|u[k]|. The triangle inequality bounds the total reduction by
(1.25 Σ₀⁹⁹⁹ |u| + 3 Σ₁₀₀₀¹⁹⁹⁹ |u|) / 2000 ≤ 0.05178144595682875 p.u.
The printed single and two-layer values require at least 0.1105 − 0.0485 =
0.062 p.u. No assertion is made that the actual simulator satisfied these
assumptions. This diagnostic does not invalidate the published experiment.

The rational weighting inequality is checked separately in Algebra.lean.
Python in bounds.py takes the printed decimals as exact rationals, computes
the final row of integer matrix powers and divides by the common denominator
to the same power. Each pair of columns in convex_bounds.csv encloses |u[k]|
or |v[k]| after division by 10¹². The step kernel starts at 0 in this file,
so it is shifted by b when applied. Bounds sum integers rounded outwards.
Matrix construction, finite sums, sampling assumptions and the connection
to the paper are outside the Lean proof. No Eq. (20) parameters are fitted.
