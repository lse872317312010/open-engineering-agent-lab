# Wróbel stress transfer · diagnosis and engineering candidates

This addition requires the [Track F engineering patch](../track_f_engineering). It leaves the
frozen sources and previous runs untouched. Run at the root of an OEAL checkout with the
[required history](../../docs/track-f-checkout.md) and the same optional research packages
as the prior engineering run. Byte replay used CPython 3.12.14, NumPy 2.3.5, SciPy 1.17.0
and jsonschema 4.26.0 on Linux. No network, hardware or author measurements are used.

```sh
export PYTHONPATH=src:. PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m experiments.track_f_shaft outputs/f-shaft
python -m experiments.track_f_shaft outputs/f-shaft --verify
python -m pytest -q experiments/track_f_shaft tests/test_track_f_checkout.py
```

Choose a fresh directory for generation. Verification rebuilds the evidence in a temporary
directory, uses the inherited Git and producer checks and compares the entire inventory.
Use a fresh run and verify it locally if the runtime or native snapshot changes. Open
`index.html` offline. The DOI result, provenance, ledger, raw traces and view travel together.
The historical `drive.csv` SHA-256 is in provenance. To compare the two retained prefixes
bytewise, keep its header and only rows starting with `1,1,1,` or `1,1,0,`, respectively,
including each LF. Compare the digest with `parameters.prefix_sha256` in `data/report.json`.

## Boundaries and clock

[Wróbel, Śleszycki and Majdański, Energies 18 (2025) 6113](https://www.mdpi.com/1996-1073/18/23/6113)
supply Eq. (1), the observer form in Eqs. (11)–(18) and the §6, Table 3 stand parameters.
See the [anchored notes](../track_f/wrobel/source.md) and [values](../track_f/wrobel/input.json).
Only the known-parameter model is exercised. The explicit partitions and control law,
objective, fusion memory, denominator handling, exact author trials and measurements
remain unavailable. The inherited [finite-alphabet controller](../../benchmarks/track_f_synthetic.py),
its gains, 5 ms clock, constraints, PI, excitation and the changes here are engineering
experiments. The paper's 500 µs ode1 step is distinct from the native integration below.
These checks grant no scientific acceptance, hardware validation or controller admission.

The OEAL undamped SI joint has unit ratio, equal inertias 0.0044 kg·m²,
T₁ = T₂ = 0.203 s, Tᶜ = 0.0026 s. Base speed Ω = 1450 rpm expressed in rad/s, base
torque JΩ/T₁, stiffness J/(T₁ Tᶜ). In pu, T₁ w₁′ = a − s, T₂ w₂′ = s − d,
Tᶜ s′ = w₁ − w₂. At the start of tick k, load d and target change per the original
stress schedule. The actuator applies the pending q for ten native 0.5 ms RK4 substeps.
The new command u enters the next hold. All states and queues start at zero. The immediate
comparator applies u in the current hold. PI uses motor speed, conditional integration
and the same quantizer. No substep measurements or current loop are added.

The original nominal model has T₁,T₂,Tᶜ = 0.25,0.30,0.01 s. Its three observers fuse
before an Euler correction using w₁[k] and the **applied** torque. MPC checks all
post-states of [q,u,v,v] or [u,v,v] with limits (0.8,0.8,0.6) on |w₁|, |w₂|, |s|.
The pre-state is excluded. It scores only the last three steps against the current target r,
with 3(w₁−r)² + 6(w₂−r)² + 0.5s² + 0.03a². Ties follow ascending (u,v).
Only u is committed. A refusal ends the record before the pending torque is applied.
The original synchronized PI comparison ends there too. A separate PI continuation is
compared on common prefixes. An incomplete trial has no full-run ranking.

## Reading the data

* `native.csv` uses the numeric mode order in the report. Each trajectory restarts its
  clock. Actuation is on [k,k+1) and state samples are at k+1. A final issued command
  may remain unserved. `decisions.csv` stores estimates, selected pair, predicted next
  shaft torque and worst window margins for accepted MPC decisions. The report contains
  refusals including the unserved queue. The two entries for legacy_d1 are PI and MPC.
* `contrasts.csv` holds the **same** pre-state history. A,B,C,D use nominal/estimated,
  nominal/true, matched/estimated and matched/true with the actual queue. The forecast
  residual is (B−A)+(C−A)+(D−B−C+A)+(native−D). The first term is further split by
  state via the nominal linear map. The signed local timing contrast replaces q by the
  original u at the same state. The fixed-sequence comparison shifts the entire history
  without re-optimizing. Neither is added to the residual again. Masked zeros on the
  refusal row are explicitly identified in the report. No post-state is inferred.
* `feasibility.csv` ranks the minimum future margin, independently of the tracking cost.
  The first 99 rows use k=8…18 of the delayed legacy history. They cross both states
  with both models and both timings, then add [u,v,v,v] for a common four-endpoint
  comparison with the matched truth. The last six diagnose the other refusals.
  The load component is held for each question. A bit in `pair_mask` at 5i+j admits
  the i-th u and j-th v in (−1,−0.5,0,0.5,1), counted from zero. `first_mask` projects
  to u. `first_empty_stage` is one-based, zero if never empty. Even infeasible rows
  include the best pair as a mathematical witness only.
* `witnesses.json` is indexed by CSV data-row order. Relax amplitudes to [−1,1]² with
  unchanged holds. For signed slacks bᵢ−aᵢu−cᵢv, the minimum at a feasible-box point
  lower-bounds the optimum. A convex combination p upper-bounds the minimum, giving
  p·b + |p·a| + |p·c| after maximizing over the box. HiGHS suggests witnesses.
  Rational arithmetic evaluates their bounds with the recorded Taylor remainder
  and outward rounding. This covers exact decimal parameters and binary64 input states.
  It does not bound arbitrary controls, other loads, alternative histories or infinite horizons.
* `monitor.csv` records the legacy proposal up to takeover. `windows.csv` stores the
  selected conditional plans for guard and handover, including predictions beyond
  the run end. Each peak spans a hold. Critical vertex indices use lexicographic order
  over the six loads (−0.2, +0.2) from k−2 to k+3. For each vertex take the smallest
  limit minus component peak. The diagnostic ID is the lowest index whose margin
  differs from the global minimum by at most 8 × ulp(1) = 2⁻⁴⁹ pu. The absolute
  tolerance covers binary64 cancellation at a common left endpoint. Only the ID
  uses this rule. Peak values, safety gates, plan selection and sensor budgets
  use the original unrounded data. Numeric consumers check the resulting integer
  exactly. Byte verification still requires the same numerical environment.
  This revision supersedes the pre-integration archive with direct argmin labels.
  For zero-based window rows 716 and 1339, the tied sets are 0…15 and 62…63.
  Their canonical IDs are 0 and 62. The v1 archive retains 8 and 63.

## Matched references and conservative engineering candidate

The predictor-only change retains the old bank. Truth diagnostics read the exact simulated
state and current load, held for prediction. The matched bank instead uses motor feedback
and updates the dynamics, input column and gains for the stand, retaining the original
synthetic a=0.8, p=35/s, bank seeds and fusion. This separates feedback changes from
the fixed-history factorial contrasts. The PI branch continues independently to 240 ticks.

For the motor-only alternative let x=(w₁,w₂,s), x⁺=F x + D a + E d and C=(1,0,0).
Stack the three readings from k−2 to k in y and the previous two **applied** torques in a.
Zero padding represents known rest before k=0. With O=[C,CF,CF²] stacked by rows and
L=F² O⁻¹, define U(P)=[FP,P] and Y(P) as the readings generated by two unit impulses
through P. Then x̂=L y+(U(D)−L Y(D))a with load center zero. The state uncertainty
columns start at H₀=U(E)−L Y(E) and propagate by Hⱼ₊₁=[F Hⱼ,E]. Rowwise 0.2‖Hⱼ‖₁
bounds the error for independent held loads in ±0.2 pu, the maximum magnitude in the
engineering case family. No load schedule is supplied to these controllers.

Guard adds the radius to each predicted endpoint magnitude. Let M be the componentwise
maximum of two adjacent endpoint bounds, h=5 ms, f=√(2/(T₁ Tᶜ)) and c=sec(fh/2).
The shaft oscillates about (a+d)/2. Its two sine interpolation weights are nonnegative
and sum to a value in [1,c], so S = c Mₛ + (c−1)(|a|+0.2)/2 bounds the shaft magnitude
throughout a hold. Integrating the speed derivative from the nearer endpoint adds
h(|a|+S)/(2T₁) and h(0.2+S)/(2T₂) to the two speed bounds. Require 10⁻⁶ pu numerical
headroom. Independently, each selected four-hold plan is checked at all 64 load vertices
using interior stationary points. At any fixed time the state is affine in those loads.
The separate continuous audit follows the actual applied sequence from rest without
resetting the analytic state to the numerical endpoints.

Handover initially keeps the original first command if any v passes the guard, choosing
the lowest cost admissible continuation. On the first failed request it permanently
uses the guard minimizer. The trigger reads no true load or hidden state. The matched
truth at k=14 still has feasible pairs for the original zero load. The earlier handover
addresses load uncertainty. The alternate three-hold load in the report is a conditional
counterexample only. The experiment establishes neither recursive feasibility nor a
fallback policy after refusal.

For fixed readings and plans, three independent motor errors bounded by ε add at most
ε‖FʲL‖₁ rowwise. Taking the larger adjacent gain through the same envelope gives the
conservative `sensor_sufficient_pu` per hold. `sensor_contact_pu` is the least amplitude
at which a future endpoint can touch a limit using the row support, with the state at
k−2 unrestricted except for these readings. `contact_state` is the zero-based state index.
These conditional calculations omit earlier-state restrictions and future feedback
changes. They provide no sensor specification. A hardware assessment needs calibrated
speed noise and quantization, sampling and actuator timestamps, inertia/stiffness/damping
uncertainty, actual load bounds, current-loop and torque dynamics, and protection behavior.
