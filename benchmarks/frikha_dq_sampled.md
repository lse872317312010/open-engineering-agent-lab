# Frikha Table8/10/13: bounded current-loop subsystem

Existing DOI [10.3390/en19215286](https://doi.org/10.3390/en19215286),
*Hybrid Physics–Data-Driven Digital Twin of a Six-Phase PMSM with
Experimentally Identified Parameters and Saturation Maps*, Energies
19(21), 5286 (2026), exact publisher VOR 39 pp, CC BY 4.0. Authorized local
28,935,658-byte PDF SHA-256
`04d2556d7154d084057deb616ace7ee94a318fc27bb85b417b5fff997c5eb961`.
The **generic 20 MiB ingest limit remains and actually rejects this PDF**;
dedicated exact source identity and reviewed numerical adoption only, no
repacked source, limit change or generic admission. Existing
`frontier_frikha_table10` static-map module unchanged; full six-phase topology or
substitution by a three-phase physical motor model is explicitly **not** claimed.

Run:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frikha_dq_sampled \
  --pdf /authorized/frikha.pdf --output /local/fresh-result.json
```

Core file identities checked before replay; no raw source visuals, source
bytes or traces included in output. Raw experimental records are request-only.

## Source conditions

Table5: 48 V dc bus, 5 pole pairs, 10 kHz current loop, 4 kHz speed loop,
20 kHz PWM; no mechanical or full inverter replay. Table6 datasheet nominal
R=3 mΩ, Ld=Lq=65 µH, ψPM=.0234 Wb. Table8 d/q Kp=.387, Ki=260,
designed ωn=2000 rad/s, ζ=1.5, equivalent half-sample delay. Source Eq10–21
scalar decoupled RL/PI transfer function. Source Table10 rounded nonlinear
flux coefficients in mWb powers of A, Eq35 state voltage, Eq42 differential
Jacobian, source map 500 rpm, id≤0, iq≥0, |i|≤100 A. Preserve literal
coefficients and prior reciprocal projection separately. Rmap=4.997 mΩ at
32.3 °C; map source temperature behavior isn't represented. The source
Eq48 holdout refit and speed/temp-dependent PM correction are *not* used;
these are Table10 full-map conditions only. No xy subspace, winding
connection, phase-normalization resolution or six-phase inverter loss claim.

## Independent analytic/sampled loop

Source Table8 PM66.88°, GM14.40 dB, fc953.63 Hz, BW1575.60 Hz, OS8.32%.
Analytical magnitude crossover from quadratic in ω²; exact exponential
delay compared with no delay and alternative first/second-order Padé
rational hypotheses. Rational step response by complex residues, exact
delay not falsely treated as finite rational step.

| Continuous interpretation | PM ° | GM dB | crossover Hz | closed BW Hz | OS % |
| --- | --- | --- | --- | --- | --- |
| no delay | 84.0429 | no crossing | 953.4953 | 1046.8763 | 7.03759 |
| exact 50 µs | 66.8800 | 14.3328 | 953.4953 | 1578.6326 | not evaluated |
| Padé1 hypothesis | 67.0066 | 16.4060 | 953.4953 | 1562.0775 | 8.33725 |
| Padé2 hypothesis | 66.8802 | 14.3954 | 953.4953 | 1578.5612 | 8.31879 |

Padé2 resembles source PM/GM/OS to rounding, but it is not confirmed
as author method. Source fc/BW are not exactly reproduced; no arbitrary
refitting. Closed bandwidth means −3 dB relative to unity DC.

Separate exact scalar sampled state recurrence uses current PI new-state
integral (OEAL implementation) and exact ZOH RL for old/new command
fractions; native RK4 checks every local sample from same held voltage.
Unit reference, unlimited practical voltage margin, no inverter. The 10 kHz
sampled calculation is not the continuous equivalent delay. 0/0.5/1T
hold delay: BW1780.545/1993.847/2266.298 Hz, overshoot7.7788/22.6152/61.0703%,
sampled pole radii .92978/.93011/.93041, 300 holds each. Native scalar
vs independent exact state sequence ≤1.78e−15 A. Greater sampled bandwidth
does not guarantee good transient response; no inference of actual author
controller discretization, antiwindup or hardware.

## Nonlinear dq current subsystem

This is an explicitly dq-only average-command dynamic witness: held dq
voltages, not a reconstructed stationary phase PWM. Independent reference
integrates flux state with half-size steps and finite-difference Newton
inversion, not the native current Jacobian. OEAL current PI (new-state
Euler integral), RK4 current-state equation with Table10 Jacobian and
literal vs reciprocal variants, ideal nominal controller feedforward and
opposed feedforward. One conditional 48/sqrt(3) V radial limit and 100 A
reference cap, 2000/s antiwindup are fixture conventions, not six-phase
voltage feasibility or original antiwindup. Exact pre-step equilibrium
initial integral assumed; reference changed only once. 0/0.5/1-cycle delay
is old/new dq command split; 20 kHz source PWM is context, not explicit
switch events. Enforce quadrant and 100 A map radius at native physical state evaluations
and converged flux-inversion currents (including integrator intermediate
states). Newton trial iterates and finite-difference probes may evaluate the
polynomial outside that domain internally; no out-of-domain physical state
is admitted, and no declaration of actual saturation/fault follows a guard.

11 conditional cases, 1807 completed dq holds, five rejections retained.
Six interior cases complete 300 each. Full-cycle delay literal map rejects
at tick3 despite scalar pole radius <1; four 100 A boundary steps (two
coeff variants) reject at tick1. They remain uncompleted with no late metric.
Max independent flux-state local error 1.58e−9 A. Interior -20/+20→-50/+50 A
literal, half-delay tracking tail RMS ~5.2e−7 A per axis; nominal model
also has very similar conditional current RMS ~50 A phase equivalent.
Literal map dq tail voltage −.94084/+5.12304 V vs nominal
−1.00085/+5.42526 V despite similar current, a useful identification
counterexample. Literal and reciprocal variants agree closely in this
scope only; map energy/normalization issues remain. Full-epoch failure
and opposite feedforward transient differences retained rather than hidden
by steady-state tracking.

Table13 references (0,100),(-50,50),(-100,0) A. Conditional *normalized
balanced zero-xy* phase RMS from hypot(id,iq)/sqrt2 is
70.7107/50/70.7107 A; actual source measured 70.63/49.943/70.716 A.
The first author measured mean [.85,100.005] is outside source fitted
quadrant/radius; not used as dynamic input, not an author error finding.
The other two mean points are in domain. Source analytical/DT/measured
THD labels preserved separately; no native THD inferred. Model-required
static reference voltage not measured author voltage. Distinguish current
tracking from voltage identification. No complete six-phase experiment,
original numerical reproduction, scientific or hardware acceptance.
