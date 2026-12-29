# Paper reproduction closure: source correction and classic pipeline

This is a scoped evidence index; not an acceptance of the complete papers. Fixed 24
and classic 36 cohorts remain distinct. An original source, generated
component, native plant/solver comparison, original numerical experiment, and
physical hardware result are separate gates. Prior artifacts and SHA identities
remain immutable.

## Fixed cohort: Lan et al., Eq. (11) source correction

DOI [10.3390/en18164306](https://doi.org/10.3390/en18164306). Publisher PDF
SHA-256 187b02d6bc51cc2673aee1e92a7e82674787e7cf6fde051478383c28b24a6cd1,
page 11, visually reviewed. The denominator in Eq. (11) is the product
`(1+x²)(1+epsilon²*x²)`. Earlier `benchmarks/round2_b.py` had explicitly
described its literal HTML interpretation as not visually PDF-confirmed. The
flattened HTML interpretation `1+epsilon²/x²` was a transcription mistake;
the printed equation agrees with the independently differentiated Eq. (10).
At x=100 and epsilon=0.94/1.08 the derivative is 1.4888451441597528e-5.
Thirty exact rational identity and finite-difference cases confirmed the
correct equation. This does not establish the measurement/filter details or
the paper's experimental accuracy. Retain the historical witness as a
record of the unconfirmed interpretation; do not rewrite its evidence hash.

## Fixed cohort: Dong/Zhang feasible dwell diagnostic

DOI [10.3390/en17010147](https://doi.org/10.3390/en17010147), Eq. (3–5),
(13–14), Table 2. A bounded line segment has a piecewise-linear L1 current
error; testing endpoints and feasible d/q zero-error crossings gives its
minimum. This is an independent alternative, not the paper's q-axis deadbeat
rule. In 19,440 synthetic pair comparisons, 1,620 q projections were singular,
7,544 raw dwell fractions negative, 6,295 greater than one, and 5,454 had a
strictly lower L1 cost using the segment minimizer. A fixed-speed ideal SPMSM
native stationary-vector replay used R=.15 ohm, L=1.625 mH, four pole pairs,
and explicitly assumed 300 V DC, 50 us, .08 Wb. Twelve cases, 5,006 ticks,
independent complex exact endpoint residual below 4.75e-10 A. Two baseline
100-rpm cases stopped after three ticks at 18.215 A norm under an artificial
18 A fixture threshold, and both alternative cases finished, but tracking
errors remained substantial. Candidate adjacency, PWM/order, actual flux,
bus voltage, timing and source THD are unconfirmed; no author-error or
hardware-safety claim. Retain failed and unbounded trials separately.

## Classic paper pipeline

Source provenance checked individually. As of 2026-12-29, 16 exact PDFs and two
online full texts are available in private research storage; 18 originals remain
unavailable. Related sources are recorded separately. Source screening is a
per-paper gate, not a global barrier. The following are scoped reproducible
implementations; no full paper-level or hardware acceptance is claimed.

| Paper | Scope and independent witness | Remaining gate |
| --- | --- | --- |
| LuGre 1995 (10.1109/9.376053) | Table I, Eq. 1/3/4, Fig. 5/6: 45 scalar checks, 128 RHS comparisons; projected native mechanical load 25 s, two RK4 resolutions 814587 steps; independent Radau fine speed residual 1.662e-7 m/s. Generated normalized held-velocity component 3000 steps, peak force residual 2.84e-14 N. | Fig. 8/observer, original curve numerical criteria, measurement data. |
| Briz et al. 2000 (10.1109/28.845057) | Fig. 9, Table I conditional RL projection, generated complex PI, 48 cases with 0/1 added tick delay, 38400 total ticks in 2 RK4 resolutions; exact ZOH independent fine residual 8.709e-8 A. | Author PWM/measurement timing, true induction model and original experiments. |
| Wallscheid/Böcker (10.1109/TEC.2015.2473673) | Fig. 2 from Table I: four nodes, two boundaries; 16 fixed scheduling conditions, 9600 source 1-s Euler samples, direct edge energy balance and independent matrix exponential; RK4 residual 4.066e-7 K. | Exact reference coolant temperature, source loss LUT, partition coefficient scaling, original validation. Synthetic externally supplied losses, not author data. |
| Katz 2018 ([MIT](https://hdl.handle.net/1721.1/118671)) | Appendix C exact scalar RL and distinct old vs updated integrator timing. 48 cases 12000 native ticks, independent exact ZOH residual 3.01e-7 A; 3000 paired trajectories with equivalent linear new-state gains. | Actual PWM, clamp semantics and measured bandwidth, no deployed code defect claim. |
| Gao et al., IROS 2017 | Eq. 16, Tables I/II, source 334 permille example independently regenerated as 333.58668. 364 generated/direct cases, 12 synthetic native mechanical closed-loop cases, 6000 ticks, independent DOP853 speed error 4.34e-9 rad/s. | Table III source data and calibrated output torque scale; static law does not model zero-speed stick/slip. |
| Wensing et al. (10.1109/TRO.2016.2640183) | Fig. 3/4 and Eq. 8, 13, 17–20. 9 rigid and 9 SEA ideal-spring cases, 23375 native RK4 ticks; analytical and independent matrix ODE force residuals 1.34e-5 N and 9.50e-6 N. Generated normalized coefficients checked on 36 conditions against physical generalized modes. | SEA low 13.4742 Hz vs 13.5 Hz printed; rigid 79.8806 Hz vs 79.7 Hz failed the initial ±0.1 Hz gate, source parameters approximate. No unilateral contact, complete robot or hardware bandwidth validation. |
| Zmood/Holmes PR (10.1109/TPEL.2003.810852) | Table I analog current loop projected into native scalar RL model, 12 cases/144000 RK4 ticks, independent adaptive residual 7.98e-4 A. At synthetic sensor 100 us, sensed complex amplitude residual 3.15e-8 A vs physical current residual .314159 A. Exact held-error resonator verified for factor 1/2 gain-normalization variants, 1000 ticks each. | Source Eq4 half-shift/Eq7 normalization, Fig7 sensor port/time constant, actual PWM and three-phase measurement. No source gain/port error conclusion. |
| Le Tien et al. (10.1109/IROS.2008.4651049) | Table I four parameter sets, 300 independent passivity formula cases and 12 native joint cases/48000 ticks, independent residual at most 4e-11 rad/s and 1.46e-8 Nm. Generated held measured-speed/actual-torque observer 4000 ticks. | Measured elastic vs total torque incl. damping, stiction/energy guard, original seven-axis MIMO controller, experiments and hardware. |

| Colgate/Brown (10.1109/ROBOT.1994.351077) | Eq2–4 strict ideal in-wall passivity b > KT/2+abs(B), 18 formula/closed prescribed path checks and 18 isolated bilateral native cases, 9000 ticks /144000 RK4 substeps, independent exact state residual below 3.13e-7 relative. Two above-bound cases isolated stable yet positive closed-path work. 900 generated ticks over 1ms/10ms sample settings. | Actual unilateral contact, human/operator dynamics, encoder quantization and filtering, measured hardware. Isolated stability is not passivity. |


Katz original dynamometer CSV and 100x100 lookup maps were separately
identified at [author commit de121f7](https://github.com/bgkatz/actuator/tree/de121f7d1f2b97f93e59c13f808778333ce42d49).
Raw CSV SHA-256 c6b5fea82d6ff438903ee2eff99c66e2af761a643cbdf1bc6e22fa5189fe68fd,
67,320 samples, a clock reset at row 33,589. The original map and CSV bytes
are not distributed here. A declared 1-second steady-window gate found zero
qualifying windows; the data is power characterization, not phase-current
bandwidth or PWM measurement. This does not close the original experiment gate.


### Le Tien printed Eq. (18) identity check

Official [DLR paper](https://elib.dlr.de/55742/) PDF SHA-256
1e30d6505df0dcaf8c68d7fefc80a8f96ff0a5275c1636b6f4a429b9a044646f,
printed p.3791 visually checked. Direct differentiation of the storage
in Eq. (16) using Eq. (14) gives the viscous contribution
`-fv*(w-nu)^2`, whereas the printed Eq. (18) shows the two separate
negative squares. The cross term from differentiation is necessary:
with Table I joint1 fv=5.640 and w=nu=1, exact Coulomb estimate,
the corrected residual is zero W whereas the literal expression is -11.28 W.
The corrected total remains nonpositive under the stated Coulomb and
viscous conditions; this is not a rejection of the paper's conclusion.
A synthetic incomplete elastic-only torque port produced peak positive
augmented power .05693 W and .00767 J accumulated; stiction produced
.27708 W and .00307 J peak. These are independent fixtures, not source
measurement statistics. The source explicitly recognizes stiction
limitations and the proposed energy-monitor response. The generated
held-speed observer is not a proof of sampled-system passivity.

### Zmood/Holmes physical vs sensor-current port

Official source SHA-256
b3bd83b4040d0365fec30c6e0639ee3ff6f18f476f517ad80fe70dc6a874221d,
p.817 Fig.7 and p.820 Table I. At ideal resonant frequency the
feedback-sensed current tends to reference. With a first-order sensor
time constant tau, physical current phasor tends to
`(1+j*omega*tau)*reference`; 10 A, 50 Hz, 100 us gives a .314159 A
complex difference. Actual sensor tau and source PWM unknown, so do
not equate zero sensor error to zero physical error or infer a defect
in the source hardware. The 50 us held-error PR is a separate
discretization fixture and not the paper's analog implementation.

### Hori related IEEJ source (not target IEEE 1999)

Official free-access [1997 precursor](https://doi.org/10.1541/ieejias.117.50),
exact PDF SHA-256 3f43ca3923ebb335a51178e47bdc9b2bdc23509aa8c30cfd158f6462d308accf.
Twenty normalized Eq. (13–15) combinations, intersection error below
8e-15; nine nominal native two-inertia cases, 72000 ticks,
independent load-speed numerical residual 1.55e-9. The 1999 IEEE original
(10.1109/41.744407) remains unavailable; no target-paper credit, no
parameter mismatch, backlash, limit, or hardware validation.


The current compiler deliberately does not implement arbitrary function calls,
mechanical dimensions or continuous solvers. Normalized states and explicitly
declared physical conversion factors plus deterministic feature adapters
were used for LuGre, the four-node thermal network, Gao friction and Wensing modes. These are supported
discrete components, not a second general interpreter. The existing compiler
and historical source pins are unchanged. Thermal four-node geometry is not
silently substituted with the existing three-node joint thermal model.

The public repository must not contain downloaded paper PDFs, raw third-party
datasets or unreviewed author code. Only reviewed transcriptions, independent
implementations, scoped test fixtures and source identifiers belong here.

## Re-run the binding gate

The exact reviewed transcriptions and twelve specifications (Katz has two distinct
state orderings, Zmood two explicit gain normalizations, Colgate two clocks) are stored in `examples/paper/classic_*.md/json`. Use the
existing compiler and source manifest, either through the paper CLI or:

```bash
python -m benchmarks.classic_paper_components outputs/classic-paper-check
python -m unittest discover -s tests -p test_classic_paper_components.py
```

The bounded check verifies the source-anchored discrete components and negative
adapter inputs; the output directory must not exist. It does not rerun the
longer independent plant experiments indexed above. The native traces and
independent reference experiments are retained separately. No new solver,
external dependencies, imported originals or CI workflow are introduced.
