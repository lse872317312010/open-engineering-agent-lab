# Wang IASMO/FPS-PLL sampled observer and conditional angle feedback

Existing DOI [10.3390/act15030134](https://doi.org/10.3390/act15030134),
Xiang Wang et al., "Sensorless Strategy for Controlling SPMSM Combining
Improved Adaptive SMO and Finite-Position-Set PLL", Actuators 15(3),134
(27 February 2026). Exact CC BY4 17-page publisher PDF, 2,430,142 bytes,
SHA-256 736c153e733cd3aabc18a2a4c90ea56bda00f38cc88a62ea2855152f73d929bb;
official https://mdpi-res.com/d_attachment/actuators/actuators-15-00134/article_deploy/actuators-15-00134.pdf.
No source/image/raw measured data distribution. This is additive to the
already reviewed finite angle search, Lyapunov counterexamples and ideal
derivative/native stationary port benchmark, not another DOI.

## Exact source and limits

Section 3: source 400 W, 1.27 Nm, 3000 rpm, R=.27 Ω, L=.68 mH, flux=.012475 Wb;
1200→1400→1600→1400→1200 rpm experiment. Initial forced acceleration before
sensorless switch. 4 kHz sample, source Table1 6.12/101.61/61.26 µs,
position standard deviations .0975/.017/.0136 rad for SMO/64-step/20-step
methods. The raw position/current waveforms, actual parameter normalization,
numeric IASMO gains, selected λ/η, pole pairs/inertia, DC bus, current PI
and LPF cutoff values, implementation timing and speed-loop gains are
unrecovered. Source discusses λ=.85/η=.8 examples, not final gain values.
Fig2 includes EMF LPF and speed LPF; no exact filter realization specified.
No source speed/controller/hardware reproduction.

## Conditional experiment and independent checks

Use source Eq3 current observer, Eq6 integral sliding surface, Eq7 tanh,
Eq8 reaching voltage, Eq9 adaptive voltage rate. Existing OEAL typed
scalar compiler generates current, integral and adaptive state increment
using old state; tanh/exponential evaluated externally at old surface.
Explicit Euler is a declared digital implementation candidate, not
known author firmware. Independently compare scalar updates and source
Eq16/FPS angle search. Native fixed-known-speed dq PMSM integrates each
applied stationary αβ voltage for one sample with 16 RK4 steps; independent
stationary complex exact RL+rotating back-EMF recurrence never calls native
RHS, transforms or RK4. The reference shares actual commands rather than
a separately adaptive controller.

Observer gains must satisfy the Eq6/9 domains. At zero surface small-signal
gain g=a1+a2*a, state [e,integral(e),K] has characteristic coefficients
1,(R+g)/L,(g*χ+k)/L,k*χ/L (independent characteristic root vs matrix
eigenvalue). Explicit Euler local radius max|1+Ts*λeig|<1 guard. This
only tests zero-surface local perturbation, not time-varying rotating-EMF,
nonlinear adaptive gain increase, saturation, disturbance or closed-loop
global stability. χ=R/(2L), λ=.5, η=1/A, tanh a=2/A; five declared
gain tuples a1 V/A, a2 V, k V/(A*s): normal(2.5,.135,1500),
weak(.27,.135,1000), fast(1.5,.75,4000), excessive Z(3,1.5,2000),
excessive K(.27,.135,5000). Normal candidate chosen after an exploratory
standalone stationary fixed-speed model sweep, no held-out source tuning
or identification of author gains. Weak and fast retained even if
local sampled pole guard passes and dynamic runs fail.

Fixed assumed 48 V bus, initial known 0/2 A dq, conditional 200 Hz native
PI and 2→3 A q-reference at tick300, nominal R/L/ψ decoupling using
known prescribed speed; 2/4 assumed pole pairs, no mechanical speed loop.
First 100 periods known angle while observer runs starting with known
current and zero integral/adaptive state. This is not actual source
IF acceleration or sensorless startup. Then true angle oracle comparator
or causal angle feedback from current sample/old observer state and
one-pole exact-discrete αβ low-pass (1000/200 Hz or bypass).
No additional computation delay assumed. Observer current step uses
the selected physical held voltage for k→k+1; stale-voltage negative uses
previous held command. Model mismatch observer-only R×1.5/L×.7.
FPS fixed base vs literal mutating base, correct signed reverse vs
uncorrected source positive-rotation sector and zero EMF guard.
Speed difference is raw diagnostic, not source filtered speed nor
feedback. Reverse signed comparator uses known speed sign, not an
independent signed-speed estimator. All guard failures and no-feedback
warm-up prefixes retained. Metrics use completed post-warm-up prefix only,
not equal-length if rejected. No author hardware/scientific claim.

## Actual reviewed aggregate

Result SHA-256 fd7670839db6240f9e5dbd087bbe9844a98be1de768493ea273315ddcdfdf717.
18 declared conditions: 13 complete600-period runs, 2 nonlinear guard
failures at86/26 periods during warm-up, 3 pre-run guards (2 sampled
local poles and zero-speed excitation). 7,912 native periods, 126,592 RK4
substeps, 6,500 post-warm-up periods and210 PI clips. Independent native
max3.52e-9 A, compiler current/adaptive state difference ≤5.69e-14 A/V,
integral and EMF/FPS projection difference zero.
Local continuous poles stable for all five gain tuples; weak/fast
Euler radii .94883/.94997 but fail warm-up, excessive Z/K radii
1.17204/1.09961 reject pre-run. Thus local pole admission cannot imply
nonlinear sampled observer stability; not evidence author hardware fails.
Assumed 4-pair 1200/1400/1600 rpm normal FPS angle RMS .009508/.012399/.015327
rad; actual d tracking RMS rises .05838/.08001/.10013 A even though q
tracking ~.04 A. 1600 rpm LPF200 Hz angle RMS .36794 rad, bypass .04626 rad
versus 1000 Hz .01533 rad; observer/filter phase can partially cancel, not
proof the chosen filter is globally optimal. Mutating-base .05224 rad.
Stale physical voltage uses **one entire previous period** RMS
1.08958 rad and d/q tracking [4.80538,1.92600] A, mismatch angle .03294 rad
with *smaller* filtered EMF norm error (.28589 V vs .60362 nominal);
EMF vector RMS cannot substitute angle performance. Reverse unsigned
angle RMS3.13285 rad and q tracking5.22623 A, known sign branch .014389 rad
and q tracking.040411 A. No real source angle or load trace comparison,
only different conditional test scope and old source labels.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wang_iasmo_sampled \
  --pdf "$ABS_LOCAL_PDF" --output "$ABS_FRESH_JSON"
OEAL_WANG_IASMO_PDF="$ABS_LOCAL_PDF" OEAL_WANG_IASMO_RESULT="$ABS_FRESH_JSON" \
  PYTHONPATH=src:.:tests OPENBLAS_NUM_THREADS=1 python -m unittest discover \
  -s tests -p test_wang_iasmo_sampled.py
```
Exact source hash checked before numerical imports, source table parsed using
existing Poppler adapter. Negative input tests mutate only temporary copies,
never operator-local source. Output exclusive atomic publication; no overwrite.
No Simulink/hardware or author full scientific acceptance.
