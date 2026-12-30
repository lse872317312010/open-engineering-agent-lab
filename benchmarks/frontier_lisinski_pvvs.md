# Lisiński/Tarczewski PVVS-MPCC, exact source and conditional native current loop

Hubert Lisinski and Tomasz Tarczewski, "Model Predictive Control with Novel
Preliminary Voltage Vectors Selection for PMSM Drive", Electronics 15(17), 3814,
25 August 2026. DOI [10.3390/electronics15173814](https://doi.org/10.3390/electronics15173814).
Exact 17-page publisher CC BY 4.0 PDF 23,780,557 bytes:
`0dfbd0e52008b33180ae8ae08b2501125f4e9c392dca8a691bb9198a01947292`.
Public source:
https://mdpi-res.com/d_attachment/electronics/electronics-15-03814/article_deploy/electronics-15-03814.pdf
No source PDF, figures, or raw traces are packaged.

## Source metrics and parameters

Exact PDF page 8/Table 1 confirms R=1.05 ohm, L=12.7mH, flux=.2544 Wb,
p=3, VSI gain Kpp=100, switching and sampling 10kHz. Eq9 yields
zeta=161.29 as reported on page 9. Table 3/4 page 10/11 actual author
step-response aggregate arrays (order CCS-MPCC1, CCS-MPCC2, deadbeat,
PVVS) are extracted, maintaining nominal and +50% controller inductance
separately. Proposed q-current ripple .31 A p-p is higher than CCS-MPCC1
.25 A and CCS-MPCC2 .29 A both nominal and mismatch; proposed d-current
ripple .23 A is lowest in those tables and unchanged. Proposed rise .70 ms
and overshoot .09/.15 A nominal/mismatch. Table5 page12 measured average
27.22/24.83/28.33 µs, maximum 30.02/26.91/31.26 µs (CCS-MPCC1, deadbeat,
proposed) are source microcontroller execution summaries: proposed max
31.26% of 100µs sampled period, not whole-loop WCET. The source oscilloscope
800kHz and five fundamental periods/50 harmonics are distinct from
10kHz controller. No original sampled currents, FFT trace or hardware
data obtained; source aggregates only.

## Model confirmation and counterexamples

Generated OEAL scalar arithmetic implements Eq2/10/11 forward-Euler,
Eq4/5 four signed **absolute** quadratic candidate voltages, Eq9 gain,
Eq12 squared current cost. Normalized VSI command is converted to physical
voltage by Kpp; four candidates limited to 100V circle, not 100V/axis.
At nominal zero-start per-axis maximum step .78740 A, simultaneous
per-axis error would request magnitude 141.42V before clipping. Eq7's
printed rho_q omits speed on PM term whereas Eq2 and Eq11 include it.
At zero speed this gives a spurious -0.006009 A increment with zero
current/voltage, versus zero for Eq2. At +100 rad/s the signed-speed
Eq2 predicts -0.600945 A over one Euler step, exact continuous held
voltage -0.598378 A q. At negative speed the exact sign reverses.
Keep the printed discrepancy, do not infer source firmware error.

At exact zero current tracking, all four absolute candidates collapse
to 0 V. Nonzero speed requires 19.08/76.32 V at 25/100 rad/s to maintain
the zero-current state; no exact equilibrium at zero error from these
four absolute candidates alone. This does not preclude effective speed
control by the author's outer PI adjusting q reference. It also means
small peak-to-peak ripple is not equivalent to small current reference
bias. A voltage feed-forward offset is not added, because not bound by
Eq4/5. Source figure 2 puts delay comp before selection while Eq4/5
names measured k; both magnitude epochs are retained rather than guessing
author implementation.

## Native conditional experiments

Four fixed mechanical speeds (0, 25, 100, -10 rad/s); current reference
0 for 40 ticks, +2A to tick239, -2A for final160 ticks, d ref=0; this is
a deterministic test, not the source speed-step or FFT experiment.
The held command selected last tick is actually applied this tick;
two-step candidate cost uses predicted k+1 state. Candidate magnitudes
use measured k or predicted k+1. At +50% controller L both possibilities
are retained: Eq9 zeta recomputed (scale L also +50%), or frozen nominal
gain. 24 runs, 400 holds each, 9,600 native holds and 38,400 substeps.
Fixed speed is a conditional mechanical clamp, not author speed-loop
simulation; only electrical derivatives from existing OEAL PMSM are
integrated by four RK4 substeps per hold. Independent closed-form complex
dq hold uses the analytic exponential. Compiler voltage/prediction/cost
is independently compared against complex Euler, not merely re-executed.
Both source-nominal and mismatch failures are preserved.

At nominal 100 rad/s predicted-k1, terminal q bias +0.670777 A despite
near-zero q ripple. At zero speed +50% L/recomputed gain, measured-k
terminal q ripple 1.66445 A vs predicted-k1 zero; these depend on the
candidate epoch and gain interpretation, not source Table 3/4 reproduction.
The output retains every branch and terminal window (last 60 holds).
No author speed PI/Luenberger state layout, measured-epoch processing,
PWM realization, exact delay scheduling, mismatch gain policy, noise
or switching logs inferred; no source full-loop/hardware acceptance.

## CLI

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_lisinski_pvvs \
    --pdf /authorized/article.pdf --output /local/result.json
OEAL_LISINSKI_PVVS_PDF=/authorized/article.pdf PYTHONPATH=src:. \
    python -m unittest tests.test_frontier_lisinski_pvvs
```

Exact PDF tested before extraction; requires Poppler. With no operator
source, only original table test is skipped. Native test explicitly
requires NumPy. Output is derived numeric aggregate, not raw source.
