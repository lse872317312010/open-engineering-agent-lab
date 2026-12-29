# Synchronous reluctance current control, 2016

The target article is by Hinkkanen, Awan, Qu, Tuovinen and Briz,
[IEEE TIA 52(2), 1530–1541](https://doi.org/10.1109/TIA.2015.2495288).
[Peer-reviewed Aalto manuscript](https://aaltodoc.aalto.fi/bitstreams/07f00dbb-c6f9-485e-b895-9929b8d66d97/download).
Use Table I, Sec. VI-B, Figs. 4 and 5 and Appendix B. Only an independently
written equation transcription is included. The source hash refers to that file.

## Numerical experiment and checks

The task is to test whether a stator-held voltage and a one-period calculation delay
permit the desired diagonal first-order tracking of a salient machine, including the
effect of using wrong q inductance. Form the rotor-coordinate continuous matrices
A = inv(L)(-R I - ω J L), B = inv(L), J = [[0,-1],[1,0]]. The upper blocks of
exp(T [[A,B],[0,-ω J]]) give F and G for the stationary hold. This uses the existing
benchmark dependency SciPy (BSD, pinned 1.15.3), without a new numerical solver.
Use Eq. 30 and the complex-vector coefficients in Eq. 33 with nominal L only.
Design 2 takes Ψ = I in both Eqs. 19 and 21. Keep Appendix B separate.

The controller is confirmed before the plant run. Each held vector is applied in
stationary coordinates by OEAL's fixed-speed electrical RK4 projection, with the
inverse Park angle advanced by one period at issue. The SyRM has no magnets. Use a
dedicated fixed-speed parameter record for the zero-flux limit, keeping the native
PMSM constructor and all study gates intact. The mechanically constrained speed
discards the mechanical derivative. A unit inertia placeholder is used only in that
unused derivative. There is no DC-link limit in this ideal experiment.

- Check the exact rational affine coefficients of the fixed scalar recurrence and
  old-state/port semantics. Reject an altered sign, clock, assumption or state mapping.
- Cross-check 321 samples from 0 to 160 ms against a separately implemented
  stationary flux DOP853 reference, including all current components (2e-6 A,
  existing fixed-speed budget), commands (2e-4 V), and old sums (5e-5 A).
  The latter two limits are local numerical checks, not publication tolerances.
- At the nominal point check Eq. 32 within 2e-6 A. Check the response starts
  at k+2 and the initial q excursion stays below 2e-6 A for Design 4.
  An uncompensated angle and a missing delay must each violate the current budget.
- Preserve the mismatches with nominal controller gains. Compare the first positive
  q step for ringing at half inductance and slower 90% crossing at twice inductance.
  These are local tests of published qualitative trends.
- Compare all 16 gain entries to each printed appendix block at the same absolute
  0.002 p.u. budget for rounded machine and gain values. Also record discrepancies
  beyond half a last printed decimal. This is a diagnostic budget chosen after an
  initial gain audit. It cannot certify digit-exact reproduction.
- Actual bench data, saturation experiments, intersample PWM, software-in-the-loop,
  formal proof and hardware acceptance are outside this numerical reproduction.

## Reproduce offline

Start at the repository root in a fresh environment. Use Python 3.12, the NumPy
and SciPy versions in `benchmarks/p6-requirements.txt` and the existing OEAL dependencies.
The numerical run needs no new solver or API account. Install dependencies ahead
of the offline steps. Set one BLAS thread for the reference comparison.

```sh
export PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1
python -m oeal paper-discover --offline \
  examples/paper/hu-discovery.json examples/paper/motor-control-discovery.json \
  examples/paper/drive-control-discovery.json examples/paper/drive-observers-discovery.json \
  --output outputs/queue.json
python -m benchmarks.reproduce_hinkkanen outputs/d4 --design 4 --queue outputs/queue.json
python -m benchmarks.hinkkanen_stability outputs/stability
python -m benchmarks.reproduce_hinkkanen outputs/d2 --design 2 --queue outputs/queue.json
```

The last command deliberately reports a nonzero status. Inspect the saved record.
Only `appendix_b` should be false for Design 2. Unexpected failures, missing evidence
or unexpected success require review. Each path is created exclusively. Use the
existing queue if it was already created by the [catalog commands](paper-discovery.md).

The driver enters the public paper CLI before calling the native plant, and replays
the actual closed-loop controller inputs with `run-algorithm`. To repeat this part
without numerical integration, use the following example. The checked-in Design 4
specification must match the independently checked numerical proposal.

```sh
paper=examples/paper/hinkkanen_syrm.md
f=outputs/manual
python -m oeal paper-ingest "$paper" --source-kind transcription \
  --candidate outputs/queue.json 10.1109/TIA.2015.2495288 --output "$f/source.json"
python -m oeal generate-algorithm examples/paper/hinkkanen_d4.json --paper "$paper" \
  --source "$f/source.json" --output "$f/model.json"
python -m oeal confirm-algorithm "$f/model.json" --paper "$paper" --source "$f/source.json" \
  --profile hinkkanen-syrm-eq24 --output "$f/confirmation"
python -m oeal run-algorithm "$f/model.json" --paper "$paper" --source "$f/source.json" \
  --sequence outputs/d4/nominal/sequence.json --output "$f/run"
cmp outputs/d4/nominal/run/trace.csv "$f/run/trace.csv"
```

## Evidence and interpretation

The [original numerical setup](https://aaltodoc.aalto.fi/server/api/core/bitstreams/7dc81815-79ce-475b-9760-fa8f948e8023/content)
is available through an indexed Aalto manuscript. Direct retrieval can be restricted.
See the [author record](https://research.aalto.fi/en/publications/current-control-for-synchronous-motor-drives-direct-discrete-time/)
and the [local transcription](../examples/paper/hinkkanen_syrm.md).
The reviewed profile confirms only four scalar equations at one operating point.
Each of the four fixed gain sets has 28 arbitrary-state probes, 120 sequential ticks
and a separate confirmation ledger. Integer, decimal and SI conventions matter.
The controller uses the old current error sum, so the apparent integral gain already
contains the time factor. The first nonzero current after tick 40 occurs at tick 42.

The primary binding computes the controller gains from a block exponential (Design 4)
or a first-order approximation (Design 2), rounding only the generated parameters to
11 decimal places in SI. The separately written reference integrates four basis
responses using stationary stator flux and DOP853, then propagates samples using
the resulting linear map. It also collects the gain polynomial before solving for
all four matrices at once. The printed-gain diagnostics necessarily share the
same 16 printed inputs, with separate unit conversion and a further exact sampled
plant check. Neither the reference nor the CLI supplies the authors' raw data.

| Branch | Peak current discrepancy from reference, A | First peak q, p.u. | First 90% crossing, ms |
| --- | ---: | ---: | ---: |
| D4, nominal | 1.20e-8 | 0.30000 | 4.5 |
| D4, half Lq | 2.37e-8 | 0.35610 | 1.5 |
| D4, double Lq | 7.99e-9 | 0.29995 | 11.0 |
| D4, Appendix B | 1.20e-8 | 0.30000 | 4.5 |
| D2, equations | 1.31e-8 | 0.30586 | 4.5 |
| D2, Appendix B | 1.05e-8 | 0.31173 | 5.5 |

The time is measured from the positive q request at 40 ms. The maximum nominal
Design 4 error against Eq. 32 was 1.20e-8 A. The wrong inverse Park angle gave
7.57 A error, and removing the control delay gave 1.69 A. At half Lq, q crossed
the requested value nine times before the reversal, ignoring deviations below
the numerical tolerance. The worst 64-substep difference was 1.54e-9 A.

Design 4 has one rounded gain difference above 0.0005 p.u., with a maximum
of 0.001047. All 16 Design 2 differences exceed 0.0005. The largest is
1.258217 p.u. at the q,d entry of K1. Between 20 and 40 ms the largest signed
q excursions were −0.111873 p.u. for literal Design 2 and +0.192826 p.u.
for the printed branch. This is an unresolved publication comparison.

The first column gives an independent check that is insensitive to rounding of
the motor data. Put a = ωTs/2. Eq. 21 with Ψ = I and Eqs. 30 and 33 give
Kt proportional to exp(aJ)L. Thus Kt(q,d)/Kt(d,d) must equal tan(a) = 0.324920.
The two printed entries 1.049 and 1.444 allow only 0.725857 to 0.727052 after
half-digit rounding in both. The intervals exclude the required direction.
The full-period ratio tan(2a) = 0.726543 lies inside the printed interval.

As a post hoc diagnostic only, recovering G from the rounded Kt suggests a
difference in the voltage input map. Keeping Euler F and using the exact
zero-resistance G reduces the maximum gain difference to 0.000866 p.u.
That observation is outside all checks. It neither identifies the original
implementation nor establishes an erratum.

For Figs. 2–3 the pole audit compares the delayed state transition matrix to
the cubic companion from Eq. 29. They share gains and linearization. The sweep
covers 5 to 500 Hz in 5 Hz steps and positive parameter ratios 0.05 to 2.50
in steps of 0.05. It omits zero bandwidth and singular inductance. All 100,000
sampled stability classifications agreed (maximum radius gap 3.46e-11).
The highest stable unity-ratio Design 1 grid points were 70, 145, 25 and 110 Hz
in panels 2a–d. These are grid-specific, with no claim of matching exact boundaries,
original pixels, author samples or the hardware experiments in Figs. 6–8.

## Optional fixed-list component check

```sh
python -m benchmarks.xiang_dft outputs/xiang
```

[Xiang, Zhou and Wang](https://www.mdpi.com/2079-9292/15/12/2722) use a 10 kHz clock.
The [transcription](../examples/paper/xiang_dft.md) separates Eqs. 7–14 from the
unavailable learned compensator. Both windows use synthetic 200 Hz excitation and
ideal continuous decoupling on the OEAL native motor at fixed speed, retaining
Table 1's 1.2 Wb value. At 1,000 rpm the required q voltage exceeds 500 V.
No bus feasibility or actuator recommendation follows. One 20,000-sample transform
uses two 10,000-row stateless CLI term batches, with global oscillator phase and a
single final sum. No replay limit changes. The generated ratio model runs once at
the end of each window. The positive-sine and one-argument phase interpretations
are diagnostics. Reversing the Fourier sign alone negates L. A quadrant change
can negate the resistance returned by the one-argument angle method.

The independent RL solution and FFT agree within 3.84e-8 A and 2.29e-14
per normalized phasor component, respectively. The coherent window recovers
2.00000003 Ω and 1.20000001 mH. A single stale current sample gives 1.79523 Ω
and 1.39001 mH. Startup, added noise, a partial cycle and a held injection
provide separate negative controls. The partial-cycle frequency fit uses
sine and cosine regression at the true frequency to expose floor-bin leakage.

Expect exit 1 with `table2_r` and `table2_l` false. Half-unit rounding intervals
around the printed phase and ratio do not overlap the printed R and L intervals
at zero dead time or the L interval at 1 µs. This is a direct substitution check.
The original averaging procedure is unknown. No original training set, independent
holdout, weights, PWM reconstruction or sensorless compensation experiment is claimed.

## Offline inspection

```sh
python -m benchmarks.hinkkanen_review outputs outputs/experiments.html
python -m pytest -q tests/test_hinkkanen.py tests/test_xiang_dft.py tests/test_paper_discovery.py
```

The report verifies the evidence and confirmation ledgers, current implementation
digests, source and model identities, signal graph, sampling clocks, raw data,
controller replay and pole grid. Include the optional Xiang folder before rendering
to view its seven signal sets. The fixed inventory appears only for the exact recorded
queue. The same Python and numerical environment is recommended for byte-level replay.
Use each experiment's separate `evidence.json`, `view.json`, `ledger/`, `streams/` and
run receipts. Model-only confirmation cannot promote a study. Scientific acceptance
remains `not_evaluated` and full-paper admission stays blocked.

## Design 2 follow-up

With the original four-batch queue in place, run this diagnostic in a fresh folder.

```sh
OPENBLAS_NUM_THREADS=1 python -m benchmarks.hinkkanen_design2 outputs/d2-audit \
  --queue outputs/queue.json
```

Expect exit 1 with only `appendix_b` false. Inspect `evidence.json`, `view.json`, `streams/`
and the corresponding controller replay. The prior gains, confirmation profiles and
thresholds are unchanged. The endpoint probe has no confirmation profile.

### Source reconciliation

The indexed [journal manuscript, Eqs. 19–21](https://aaltodoc.aalto.fi/server/api/core/bitstreams/7dc81815-79ce-475b-9760-fa8f948e8023/content#page=5)
and [Sec. VI](https://aaltodoc.aalto.fi/server/api/core/bitstreams/7dc81815-79ce-475b-9760-fa8f948e8023/content#page=7)
specify Ψ = I for Design 2. Write θ = ωT and R(a) for a positive rotation.
F = I + T Fc and G = T inv(L) R(−θ/2) (θ/2)/sin(θ/2). The
[2015 workshop, Eq. 25](https://aaltodoc.aalto.fi/bitstreams/6eae1e45-4121-4618-ad53-a3c311de220f/download#page=5)
and [Awan's thesis, Eq. 3.50](https://aaltodoc.aalto.fi/bitstreams/2c80d702-ec9b-41f9-b570-f6f548b9dc62/download#page=39)
give the same half-step input rotation in flux coordinates. Multiplying by inv(L)
moves the input to current coordinates. Fig. 1 and Eqs. 22–24 separately advance
the inverse Park angle by one full step to compensate the computational delay.
Use electrical 200 Hz, T = 0.5 ms and α = 2π·100 rad/s. Gains multiply column
vectors ordered d,q. The old error sum uses A per update. K₂ is dimensionless.
All 16 entries in each probe are available in `settings.gains`.

Using [Appendix B](https://aaltodoc.aalto.fi/server/api/core/bitstreams/7dc81815-79ce-475b-9760-fa8f948e8023/content#page=11)
and half a last digit (0.0005 p.u.) for each printed entry gives two independent bounds.

1. Kt = (1−β) inv(G). Its printed first column points at 35.974–36.020°.
   Eq. 21 would require θ in 71.948–72.039° on the positive sub-Nyquist branch.
2. From Eqs. 30 and 33, K₂/p is similar to I+F for p = 1−β. Put d = T Rs/Ld
   and q = T Rs/Lq. The trace gives d+q = 4−tr(K₂)/p. The discriminant gives
   θ² = (−K₂,dq K₂,qd − (K₂,dd−K₂,qq)²/4)/p² + (d−q)²/4.
   Since 0 ≤ |d−q| ≤ d+q, θ is confined to 35.902–36.145°, independently of G.

The intervals are disjoint for the stated clock. The scalar bases cancel.
Changing the angle alone cannot reconcile the equations. The best arbitrary
permutation of absolute entries still misses by 0.3122 p.u. at the SI point
(sort both magnitude lists and pair equal ranks). The three printed p.u. variants
use the frequency base, the pole-pair-adjusted speed base or all rounded clocks.

There is also a test with **no fixed bandwidth**. Keep the Eq. 21 matrix order,
so G is proportional to inv(L) R(−φ). Then K₂/p equals
R(φ) diag(2−d, 2−q) R(−φ) − θ J. Rotation preserves J and the diagonal
term remains symmetric. Thus K₂,dq − K₂,qd = 2pθ and tr(K₂) ≤ 4p.
Even after rounding, the skew difference is at most 0.340 and the trace is
at least 1.065. Hence θ ≤ 2 × 0.340 / 1.065 rad, or 36.584° rounded up.
Equivalently, Eq. 21 and the printed column would require p ≤ 0.135379,
whereas the trace requires p ≥ 0.26625. This bound uses nonnegative losses,
diagonal positive inductances and the published d,q convention. Unlike the
fixed-pole bound above, it requires that specific input-matrix structure.

### What the alternative means

A one-rectangle approximation at τ = 0 in journal Eq. 42 gives
G ≈ T inv(L) R(−θ). At zero resistance this input is exact, since the two
rotations inside the integral combine to R(−θ) for every τ. The
[later Awan et al. model, Eqs. 15–16](https://aaltodoc.aalto.fi/server/api/core/bitstreams/ad15962f-0f07-4af5-9eeb-acfa38dc2081/content#page=5)
supports that lossless input and uses a corresponding lossless state transition.
Using both lossless matrices in the 2016 placement leaves 0.7844 p.u. error.
Mixing Euler F at 0.55 Ω with only the lossless G leaves 0.000866 p.u. and five
entries outside half a digit. This post hoc hypothesis has no identified author
implementation or erratum. At 22 ms the predicted q current in p.u. is −0.06967
for Eq. 21, +0.05803 for Appendix B and +0.05809 for the hypothesis. No raw
author waveform or verified figure digitization is available to choose among them.

### External voltage cap

The [thesis, Sec. 4.3.3](https://aaltodoc.aalto.fi/bitstreams/2c80d702-ec9b-41f9-b570-f6f548b9dc62/download#page=58)
reports about 0.9 p.u. as a regulator limit in another experiment. We use that
radius as a sensitivity probe and two synthetic DC links (360 and 320 V).
No DC link is attributed to the journal experiment. The OEAL average inverter
uses the circular radius Vdc/√3. Its synthetic equivalent for 0.9 p.u. is 470.93 V.
The external clip acts on the issued vector. K₂ uses the previous raw command.
There is no anti-windup. Commands at ticks 0–318 affect samples through tick 320.
The first affected current sample must be two ticks after the first clipped issue.
The reference separately limits dq magnitude and propagates stationary flux basis
responses. Clipped cases are outside the unsaturated law's confirmation scope.
