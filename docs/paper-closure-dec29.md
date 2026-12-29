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


### De Luca 2006 momentum residual (scalar projection)

Original PDF SHA-256 af39f2424cf90ab87cebc397d0f8c6c6954b5feb2f98eac0bb3d4f08b3f424db,
source Eq. 22 and reported 25/s, 1 ms. Nine native elastic-joint fixture
cases at two RK4 resolutions; maximum continuous-reference discrepancy
3.695e-13 Nm. At synthetic 35 Nm contact, 8 Nm threshold crossed after
11 ms; a motor-command substitution can miss the crossing. This is a
model/port witness, not the seven-axis author experiment or collision safety
validation. The new compiler specification is an exact held scalar observer
step, not the author's unspecified discretization. A separate 1,500-step
held-momentum test gives 8.32e-13 Nm maximum error.

### Han 2009 linear ESO (not complete ADRC)

[Paper DOI](https://doi.org/10.1109/TIE.2008.2011621);
PDF SHA-256 998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51.
Eq. 22 / 24 discrete linear gains; 4,000-step independent matrix recurrence
matches each normalized state to 1.42e-11 or better in its declared unit.
Separate synthetic generic second-order RK4 tests evaluated 24 cases and
60,000 steps, plus 100,000 ESO stress steps. Eq. 11 literally uses
d=h0*r0^2; dimensionally consistent alternative h0^2*r0 is retained
separately, not declared the author's implementation. The complete nonlinear
ADRC and original-paper reproduction remain unconfirmed.

### Gao 2003 bandwidth parameterization (distinct from Gao friction)

Source PDF SHA-256 c0c5c00c4618ad30c16d5a1b217e4089aa1a1176638a82ed44c5e1821b1ee030,
Example 4.1, Eq. 3.10 and 4.5–4.10. The source uses 1 ms ode1 and
reports b=23.2, estimated b0=40, final observer/controller bandwidths
40/150 rad/s. Scalar normalized displacement; 18 paired 6000-tick
Euler and native RK4 cases, independently compared to affine/exact
held-state references. Positive damping position residual below
4e-11; the literal synthetic negative damping -30 condition gives
continuous maximum real pole +5.754/s and Euler spectral radius 1.00648
for 40/150. The initial overall absolute-error gate failed on
divergent cases; the negative witness is not a scientific claim about
the original implementation. Author command filtering, noise realization,
trapezoid, limiter policy and damping interpretation remain unresolved.
The source-bound fixed 1 ms old-state LADRC command/observer component
matches 5000-step independent affine recurrence to 4.55e-12 V and
1.79e-10 normalized z3 units; not an original-paper experiment or robust
plant admission.

### Related quantized virtual-wall transfer witness

[Abbott & Okamura 2005](https://doi.org/10.1109/TRO.2005.851377), author-lab
[PDF](https://mmrobotics.mech.utah.edu/wp-content/uploads/2023/01/Abbott_TRO05.pdf#page=3),
p.954 Eq.3: for their ideal held unilateral spring with
physical Coulomb+viscous friction, K <= min(2b/T, 2Fc/Delta).
A separate prescribed smooth rotary cycle 99→101→99 microrad,
same endpoint kinetic and stored spring energy, K=300 Nm/rad,
b=.2 Nm s/rad, Fc=.01 Nm, quantizer step 100 microrad,
yields +18.08 nJ work output at T=1 ms, +12.32 nJ at .25 ms.
The same trajectory without quantization is dissipative. Halving
encoder step or stiffness makes this witness dissipative; idealized
half-Coulomb compensation at the finer step restores positive work.
The native RK4 integral of applied held torque times true velocity
and dissipative terms is independently checked against analytical
work. No autonomous instability, hardware acceptance, full passivity
proof or extra classic-target acquisition is inferred.

### Kircanski & Goldenberg 1997 harmonic transmission diagnostics

Source PDF SHA-256 8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6,
pp. 226–228, 234–235, 238. Eq. 4 prose selects signed Coulomb
friction, avoiding double negation. The literal saturation prose Eq. 8
and conventional torque clamp are distinct. In Eq. 26–27, the
declared coordinate scaling gives N² times both inertia and viscous
friction; printed Eq. 27 gives N times viscous friction (N=50:
.032 versus 1.6 Nm s/rad). No claim about original implementation.
Restrained Eq. 29 with literal printed SI coefficients gives
negative origin tangent -2.53 Nm/rad; approximated Fig. 11 measured
joint stiffness is positive and Fig. 12 torque endpoint differs.
Units/scale/port identification and critical transmitting torque
curve remain unresolved. No nonlinear plant admission.

F-end-grounded Eq. 22–24 source port map requires model ratio N+1
and C-end torque (N+1)/N times flexspline sensor torque. Synthetic
linear limit with positive local stiffness from approximate Fig. 11,
source motor/load inertia and viscous damping; 8 cases, 64000 native
RK4 steps and independent held-input exact reference, max state
residual 1e-9, power identity error 2.36e-16 W. Stiffness is an
explicit approximation, Coulomb and sensor compliance omitted.
Wrong gear ratio comparison retained. The two generated diagnostics
cover 500 port maps and 1000 literal-law points (including negative
tangent), not the full nonlinear joint or original experimental setup.

### Zhu and Howe 2000 cogging torque harmonic projection

[Paper DOI](https://doi.org/10.1109/60.900501).
Source PDF SHA-256 0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db,
Eq. 1–3 and 7, Tables I–II. Fundamental order is lcm(slots,poles),
the goodness factor is gcd(slots,poles); empirical amplitude trend,
not a formal field-amplitude model. For ideal uniformly distributed
centered continuous skew, the source harmonic multiplier is sinc
of the harmonic order times skew/slot pitch; all harmonics vanish
at the first common-period shift. Explicit synthetic amplitudes
0.02/0.01/0.005 Nm only. Independent 64-point Gauss integration
agrees within 4.23e-17 Nm. Two midpoint slices at identical total
skew retain an even harmonic, so a finite stepped magnet is not
a continuous skew by default.

Native joint speed fixture, four slot/pole pairs, 12 runs,
72000 RK4 steps, independent DOP853 state residual under 3.06e-10.
For synthetic 9/8, tail motor speed peak-to-peak reduces from
0.12315 to 0.002822 rad/s, remaining initial mechanical transient.
Generated finite harmonic projection evaluated at synthetic 50us,
independent 48-node Gauss quadrature; no original amplitude/FEM,
machine bandwidth or hardware acceptance.

### Representative survey components (not original experiments)

Boglietti 2009, DOI 10.1109/TIE.2008.2011622, institutional PDF SHA-256
6ae2b3747513e57b13c220f65058351ff282827a772127233e70502bdc87e30c.
Eq. 1–4 local heat transfer: absolute-temperature radiation secant
is factored continuously as equal temperatures approach. 48 source
formula comparisons. Independent synthetic square winding 12 steady
cases and 2400 native thermal integration steps, Fourier/eigen reference;
20W at equal wall mean75 C yields different hotspots 129.018 C and
78.046 C with different source distributions. No original mesh or
author experimental accuracy claim.

Haddadin 2017 survey, exact PDF SHA-256
9c77965309d17cb2e4c1a5ae9b6975af47e539fdd86141886f20ea551dcf7d7f.
Eq. 63–64 pure-force minimum-distance line projection, nonzero force
and orthogonal moment only. 300 independent pseudoinverse comparisons.
Separate frozen synthetic 6R geometry and six native elastic axis banks,
1800 rows, ideal external generalized torque recovery max 5.51e-14 Nm;
near-singular and multiple-contact ambiguities, 10N unobservable axial
wrench and incorrect last-link attribution preserved. Contact line is not
a unique point. No true robot-wide observer or safety validation.

### Classic parameter-identification comparator components

Liu 2011, DOI 10.1109/TIE.2010.2054055, accepted-manuscript digest
e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5.
Eq. 5 and Appendix A.7–A.13 paired steady algebra fixed point:
equal speed and unchanged local non-salient parameters, nonzero
negative id and explicit denominator guards. Source Fig. 14(b)
labels omega*iq rather than omega*id in A.13; retain alternative
negative evidence. Nine conditional native electrical fixtures,
11208 records and 108000 LMS steps; independent exact integration
current difference <7.13e-13 A. Weak injection, speed mismatch and
parameter-change witnesses preserved. Generated direct comparator is
not original Adaline training, full motor system or source data.

Ichikawa 2006, DOI 10.1109/TIE.2006.870875, publisher PDF SHA
3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998.
Eq. 24–25 invariants recover R and sorted inductances from an
assumed Euler model. The source Eq. 16 sign conflict with Eq. 1
does not alone alter trace/symmetric invariants. Exact-ZOH data
cannot silently enter the Euler parameter formula, and full
rank alone does not ensure the correct clock or parameter model.
Seven synthetic native electrical fixtures, 14000 steps, independent
reference; 200us at 500rpm Euler mismatch R .31409 vs .3 ohm.
No original observer and experiment claim.

### Delayed friction and high-frequency injection projections

Armstrong et al. 1994, exact source PDF SHA-256
b132990f09161b9caa83f6066db9834ff670de3232b7027c015d6f5c12b86105.
Eq. 5 and 7 positive sliding friction history projection uses a
complete contiguous 1 ms host-supplied sample window with delay
3–9 ms (zero lag is comparison); 17,920 arithmetic checks agree with
an independent rational form to 3.56e-15. Separate 43,200 native
mechanical steps compare independent references; 5 Hz, 9 ms synthetic
same-current-speed branches differ by .773 N. The original steady
data cannot identify the lag and a cross-zero extension can violate
dissipation. No general continuous delay solver or author experiment.

Jansen & Lorenz 1995, DOI 10.1109/28.370269, institution PDF SHA-256
a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34.
Eq. 9–16 coherent ideal lossless saliency current and heterodyne
diagnostic, 16 kHz sample fixture, 135 independent rotated matrix
comparisons within 1.73e-14 A. Separate 7,840 native proxy rows show
zero anisotropy gives zero gain, a pi electrical ambiguity, two
sampling clock aliases and additional saturation-axis bias. The
source 500 Hz injection and 16 kHz sampling clock are represented;
the induction slot and original PWM/estimator experiment are not.

### Fixed-cohort incremental Choi recovery witness

A separate source-bound actual-parameter controller candidate with
temporary synthetic bus sag and limited applied voltage was replayed
independently: 39 cases, 109,200 native steps. At 2250 rpm with a
12.5 V sag (100 ms) and one-sample actuation delay, source-candidate
bandwidth rises above 45,000 rad/s; post-release RMS reduces from
2.20745 A to 1.82087 A and recovery from 30.5 to 5.9 ms with a
synthetic 5,000 rad/s cap. At zero speed without delay a cap worsens
RMS and recovery. This is not a globally optimal cap, an instability
claim, or author validation; the sag breaks the original unrestricted
tracking hypotheses. Evidence archive SHA-256
89c545e80d4d4abe269bc5cba11901754ef742a55c9557c903364398859459b0.

### Fixed-cohort He dual-sample polarity gate witness

DOI 10.3390/s26031072, Eq. 12–13. An ideal balanced sinusoid
gives uniform-angle all-phase acceptance max(0, 1 - 6 delta/pi),
delta = abs(omega_e)*Ts. Two gates at the half-carrier separation
reduce acceptance further: for 500/2000/3000 rpm, full-PWM Ts gives
87.5/50/25% and half-PWM Ts gives 92.5/70/55%. The source's signed
speed threshold does not extend to reverse operation as written;
even absolute speed and positive thresholds cannot prove polarity
under dynamics or noisy acquisition. At zero speed, dynamic d-axis
injection can cross zero while the threshold remains zero.
Eight synthetic native voltage fixtures, 9600 control periods, 128
FFRLS policy/noise cases and 153600 estimator periods were replayed
independently; native versus exact <9.30e-9 A. At 2000 rpm synthetic
20 mA sample noise, full/half gating yields R=.84231/.84025 ohm,
ungated .87456 ohm vs true .64 ohm. The gate is not a general
noise correction. Eq. 12 before/after carrier midpoint differs by
a common-mode term for unchanged signs; six balanced sign patterns
produce equal neutral-referenced voltage errors to 1e-12 V.
Original timing, device data and firmware remain unknown, and
corrected earlier Eq. 5–7 is a conditional candidate only.
Archive SHA-256
75358ec97b61f855ce6f962b58c1f134a2f201ffff4c65e19c0edcc8b4a6c154.

### Fixed-cohort Zwerger physical observability versus covariance

DOI 10.1016/j.isatra.2024.12.037, Eq. 55–59 and Appendix A.3.
At zero speed and steady current, the same terminal voltage R*i
produces identical currents for two inductance pairs (.24/.735 and
.18/.55 mH); adding identical artificial measurement-only noise
does not change that indistinguishability. Physical sensitivity has
rank 0, d-axis actual voltage excitation rank 1, dual-axis rank 2.
With noise-free dual-axis voltage PRBS, independent exact-terminal
fit returns .240000/.735000 mH. The source-candidate reduced EKF can
still stay near a wrong prior while its posterior uncertainty shrinks
to 1.09/1.485 microhenry (actual errors 30/55 microhenry). This is a
counterexample to using covariance contraction as physical parameter
identifiability, not a rejection of feedback-generated real excitation.
Eight native input histories, 16 physical fits, 64 EKF cases and
57923 epochs were replayed identically; seven posterior-domain stops
remain in the evidence. Original HIL and paper acceptance remain open.
Archive SHA-256
7820043d87c60d0802ca66f360261395302ae4f49c413c36ade95e3648eb6055.

### Briz exact-source figure comparison gate

Fig. 11 published analytical response: 30 magnitude/phase support
points checked against private original plot, maximum raster distance
1.022 pixels; matched linear resolvent residual 2.49e-16.
40 native conditional test branches, 58,040 rows, independent
held-input exact oracle current difference <=4.04e-6 A.
Fig. 12/13 experimental phase-step valleys still differ from the
original raster by more than selected two-pixel allowance under
all tested 50/100/200 microsecond clocks, voltage hold and delay
alternatives. The 20% inductance-error cross-case original valley is
about 7.13 A; the alternate continuous sign/retune/parameter cases
all dip no lower than 9.748 A. Do not infer author implementation
from this negative result. No raw author curves or full experiment.
Evidence archive SHA-256
35e45a4ea4e2ba0443d1276966e66e86f16478477101ce0c08c3d77bdd480ba9.

The three deep witnesses can be rerun offline (Choi and Zwerger independent
matrix exponential references require SciPy; no simulator or dataset download):

```sh
PYTHONPATH=src:. python -m benchmarks.cd5_choi_recovery outputs/choi-recovery
PYTHONPATH=src:. python -m benchmarks.cd5_he_zero_gate outputs/he-zero-gate
PYTHONPATH=src:. python -m benchmarks.cd5_zwerger_observability outputs/zwerger-observability
```

All three emit synthetic traces and receipt files to new output directories;
they are not hardware acceptance or source-equivalent experiments.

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

The exact reviewed transcriptions and twenty-four specifications (Katz has two distinct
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
