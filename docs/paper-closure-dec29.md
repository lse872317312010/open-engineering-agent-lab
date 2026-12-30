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

A later independent replay of the exact author lookup/CSV and thesis
figure yields 81 of 85 declared local half-stroke rectangular boxes
containing zero input power, with four misses (minimum absolute residuals
0.53847, 0.94585, 0.68541 and 0.00366 W). This is local non-exclusion,
not curve accuracy, exact zero-locus agreement, or an independent
coverage rate. Of 67,320 raw records, 61,174 are inside the map domain;
clock-reset blocks have bus-voltage medians 22.355 and 25.514 V, not a
constant 22 V. The source map preprocessing/voltage calibration is not
established and the raw data were not held out from map fitting.
The example energy-balance residual of -2.720188 J remains visible.
The source numerical power comparison neither validates the phase-current
loop nor closes a scientific or hardware gate. Latest archive SHA-256
3879f1beb8349c4bce2b064dbe67e65317afb8de873f8c5cfecba92cc94b9353.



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

A subsequent independent author numerical comparison uses the exact 2009
survey and the related [2010 Mejuto thesis](https://era.ed.ac.uk/items/d0268e23-3af7-44f0-a059-a8141cf73056),
PDF SHA-256 f69c153a6f44a7a4e030b5355722aa9e9fc40bd4f12cee0a927a19e2fa9b2b16.
The single-node 60.5 K is winding-center rise, not mean; the survey's
corrected mean is 20.2 K. The related thesis specifies 1500 W, ambient
0 C, 10x10 model mean 17.71 K and FEA mean 17.07 K. Calibrating only
one 60.5 K center value and testing two geometry hypotheses produces
22 native cases, 13,392 numerical relaxation steps and 20 held-out
mesh predictions, compared against two related figures (40 plotted
comparisons, all within the declared pixel tolerances; not 40 independent
experiments). Independent native/reference max residual 4.41e-13 K.
The two 10x10 estimates exceed the thesis FEA mean by 0.585/0.620 K;
peak gaps to the survey's numerical 35.8 K are -0.420/-0.540 K, and
to its 37.2 K FEA peak are -1.820/-1.940 K. The initial horizon-36
relaxation failure is retained; extending to 64 is numerical convergence,
not a physical transient. For thesis Table 5.3, two calibration rows
and eight holdouts produce max mean errors 0.350/0.325 K; all-ten fit
compatibility is a separate, not held-out result. These are author
numerical predictions, not measured thermal accuracy. The physical
conductance/depth allocation, full Portunus/FEA model, airflow and
hardware experiment remain unresolved. Latest archive SHA-256
44a1567138dee62266eb4778871c576fd911f98d70f401314bf02de1e4af0293.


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

## Pinned classic roster and fixed-cohort replay index

The separate 36-paper roster is now machine-readable at
`docs/classic-paper-roster.json`. It records exact-source identity,
source readiness, source-bound generated spec paths, scoped native
validation, selected publication comparisons, hardware gate and next
blocker. Evidence fingerprints identify existing private packages,
not public download artifacts. Related patents remain distinct.
All 24 classic specification files are uniquely bound to the roster.
The fixed 24-paper inventory keeps its original four gates and lists
the later deep witnesses as supplemental commands, not replacements.

```sh
PYTHONPATH=src:. python -m benchmarks.paper_inventory --classic-id 6.1
PYTHONPATH=src:. python -m benchmarks.paper_inventory --classic-output outputs/classic-index
PYTHONPATH=src:. python -m benchmarks.paper_inventory --doi 10.3390/s26031072
```

This is a status and replay index, not another simulation engine.

## Additional source protocol and voltage-boundary witnesses

Liu 2011 source Fig. 7 is approximately 157 rad/s electrical (300
rpm for five pole pairs), not the 400 rpm motor rating. The source
83.3 us clock may denote 12 kHz: 624 periods give 52 ms, with 24
periods discarded and 600 used for Data1. Literal clock results
51.9792/1.9992/49.98 ms. Separate source-count native test: 17
cases, 35088 controller periods with voltage limits and mechanics;
4 whole-path held-voltage independent DOP853 reference cases.
Current convergence at 2 ms is not guaranteed across tested
synthetic gains, yet exact optimistic voltage-circle transition
can be .456 ms. A.10–13 estimates depend strongly on prior-applied
versus newly issued voltage. Source Fig. 7 baseline q voltage
approx 13.5 V agrees with 300 rpm comparator 13.446 V, but d-axis
voltage and Table I estimates do not all match simultaneously.
Unknown original gains, filter, timing, coupled mechanics and raw
data remain explicit. Evidence fingerprint
add40ab5d24e85037a0a7ae2baacb2d739b692a052ae12b43c2be99e4cdba55d.

With a locally provided exact authorized manuscript (SHA is checked):

```sh
PYTHONPATH=src:. python -m benchmarks.classic_liu_pulse \
  --source-pdf "$OEAL_LIU_PDF" --output-dir outputs/liu-pulse
```

Xiang fixed-cohort Eq. 22 calibration/DFT, DOI 10.3390/electronics15122722.
Unmodeled linear inverter drop is indistinguishable from winding
resistance using the same reference voltage/current even over
multiple frequencies. In the synthetic .1 ohm residual case the
same reference vectors for actual 2 and 2.1 ohm windings return
2.100941 ohm after ideal nonlinear label compensation. Actual
terminal voltage would separate the two. The 28 dynamic fixtures,
18250 raw samples, 14 indistinguishable pairs and 120 zero-sequence
comparisons passed independent exact/FFT and root replay. The ideal
5V, 200Hz residual voltage phasor bound .117697 V is conditional
on fixed current, phase and source error targets, not a general
noise or inverter guarantee. This is not the author FFNN or
author experimental reproduction.

```sh
PYTHONPATH=src:. python -m benchmarks.cd5_xiang_voltage_identifiability outputs/xiang-voltage
```

## Additional source numerical comparisons

Katz 2018 Appendix p102 printed model plot corresponds to 25 us
(approx 24.44 us first stair jump), rather than the separate C.4
50 us code example. For wc=pi/10, selected eight plateau amplitudes
agree with the exact cancellation model within .002781; computed
crossover 12618.63 rad/s and Nyquist 125663.71 rad/s, PM80.9626deg,
GM16.0776dB match printed 12600/126000rad/s, 81deg,16.1dB. The
plant parameters are not uniquely implied by that plot. The actual
Fig.2-14 probe response remains unresolved: explicit raster
10–90% rise ~65.05/130.69us, caption 75/110us (definition unknown).
No one of 1674 paired engineering sensitivity cases matches all
eight selected probe features. Old versus literal update-first
zero and corrected equivalent update are separate. This is a
printed simulation model comparison, not hardware validation.
Archive SHA-256
3efada086afcfb872c2677463c52b27cf3dda4495bd8a8022370f54f5969462d.

Ichikawa additional 36000 native current periods and 72000 RLS/LPF
records replayed independently. Source Fig.4 electrical period
consistent with 500rpm and two pole pairs. Source Table II 5kHz
200us, 12bit ADC; unknown actual injection sequence, range and
feedback parameters remain hypotheses. Synthetic phase-shifted
PRBS regressors show min singular value about 3.70, same-sequence
regressors about .002527 despite full rank. Initial ill-conditioned
normal-equation comparison failure retained; stable SVD reference
agrees recursive RLS. Fig.11 R trace cannot be explained by a
standard 10s exponential LPF if the raw value is bounded by1.1
ohm, but author raw estimates could overshoot, so not a paper error.
Known-speed Eq.11 observer is not adaptive sensorless control.
Archive SHA-256
26278737360c9ed358c44bfef5630b57e1fd8395230aebe5f554de9345648e0e.

## Fang applied-voltage epoch deep replay

For source plant R=1.6 ohm, L=9mH, flux .006Wb and 10kHz,
the exact stationary-hold voltage contribution at the end of a
sample differs from an Euler voltage term by rotation and scale.
An endpoint-equivalent engineering hypothesis stages angle
theta[k]+2*omega*T and scales by G/Q; reconstructing the limited
actual equivalent requires physical R/L/speed and cannot be assumed
to be the author's model-free code. Across 112 synthetic cases and
97600 native periods, at 4000rad/s, inductance ratio2.5, 200V and
.2A command, tail RMS changes from 2.959A (issue/raw) to .009243A
(endpoint-equivalent), with no clipping. But at48V, an equilibrium
feasible same-ratio case gives 1.0148A endpoint-equivalent versus
.04037A endpoint/raw in the finite test. Neither a universal
saturation remedy nor original controller proof. Source data and
actual PWM clock remain missing. Evidence archive SHA-256
0ff1771bca1bd774e4125376b5c9e7bfc00b41b1d6120bfb2aa9d9b30c191b56.

```sh
PYTHONPATH=src:. python -m benchmarks.ab8_fang_pwm_epoch \
  --output-dir outputs/fang-epoch --grid all
```

## Huo lifted timing and source bandwidth nonuniqueness

The reviewed journal transcription reports 1370Hz simulation
and 1250Hz measured bandwidth. Original PI, R/L/flux, increments
and actual latch timing are incomplete. In 420 exact lifted
conditional PI/PWM timing fixtures, 72 stable distinct combinations
match one of those normalized closed-loop magnitude bandwidths.
Native 24×2000 periods match the exact local response to 1.04e-7;
four target-fitted hypotheses return gains near .707107 at the
reference frequencies with phase differences of about 9–10deg.
The printed Eq.8 literal under the tested same-reference timing
lacks unity DC gain (1-y/2); normalized bandwidth alone is not
absolute tracking or proof of phase margin. An additional synthetic
reconstruction does not guarantee a wider loop at fixed PI gain.
Source firmware and hardware measurements not reproduced.

```sh
PYTHONPATH=src:. python -m benchmarks.ab8_huo_lift --output-dir outputs/huo-lift
```

Wensing Fig.11 fixed test-machine proxy: the reported 100N
step, driver-current rise .875ms and foot rise3.38ms are separate
responses; .35/rise-time is an estimated bandwidth, not measured
FRF. In 18 branches and30618 native periods, a 3.407ms proxy rise
produces208.683N first peak and2.769N trough versus source raster
150.82N and54.03N. No tested force peak/trough matches two-pixel
allowance, and two bilateral fixture cases produce negative
force. Exact independent force difference2.62e-6N and energy
residual2.69e-10J validate the numerical fixture only.
Archive SHA-256
0bbb12e7981551aa99d0bf77c3c76cf60c9f54f7c2b29eb609da939043414900.

Wallscheid 2016 Fig.7: five source15min stable windows enable
conditional total-energy storage and boundary-flow comparisons,
not exact copper/iron loss-map identification. Under assumed
25C reference and bounded raster uncertainty, mean heat totals
727/447/858/853/-90W; final negative nominal preserved because
its interval also includes nonnegative heat. Under explicit
normalized source k1/k2 and unknown current hypotheses, two
source-form heat allocations can have the same total but yield
7.246K different PM temperature after 15min. 12 native held-mean
cases (10800 steps) agree independently within1.32e-7K. Exact
all-node temperatures/derivatives with known parameters could
determine instantaneous losses; this is missing-input and raster
uncertainty, not universal structural unobservability. Newer
52kW public dataset is not the original60kW machine.
Archive SHA-256
c6e269050ab267170f8c93528fde53c862efd948682be33c45a5ed57d5221264.

## Dong rotating dual-vector objective and redundant states

At the reported Fig.6 speed/torque, the true flux, DC bus, sample
period, current rating convention and FFT measurement window are
missing. Under explicitly synthetic choices, 32 native branches and
72000 periods pass independent rotating-hold exact checks. A sampled
THD 4.178% near the source hardware value 4.17% is coincidental, not
a numerical reproduction. A different same-pair finite dwell L1
minimizer can reduce dq RMS 2.18→1.455A yet increase THD
4.178→5.236%. The q-deadbeat candidate misses the quantized same-pair
L1 objective in6599 steady decisions; first-vector pruning loses
2346 comparisons across the grid. For the same physical voltage
word sequence, redundant zero choices 000/111 permit up to17.73%
fewer leg toggles with an offline dynamic-programming witness;
causal greedy is reported separately. No original switching loss
or hardware claim. Evidence archive SHA-256
7e457301cb7be7ee69d64a0f11a60cc59702166b39296e99d55ec10897575449.

```sh
PYTHONPATH=src:. python -m benchmarks.ab8_dong_rotating_switching \
  --output-dir outputs/dong-switching
```

## Jiang source-scaled load constraint witness

Fig.15 reports a 47→119 Nm load and 370rpm/2kHz. Under fixed
speed and id=0 equivalent electrical torque, q references are
7.912→20.034A. A 17A peak current circle permits at most101.518Nm
by independent analytic and numeric MTPA, while17Arms yields
144.309Nm. The paper rating convention and actual overload capability
are unknown. For the high target, exact steady stationary-hold
endpoint needs347.529V of bus at2kHz versus339.793V at1kHz;340V
is a synthetic bus probe, not the source test. 160×240 native
periods independently replayed (38400 total). At2kHz/340V nominal
printed/corrected branches give RMS5.883/6.695A, exact radial2.279A
and nominal endpoint optimizer1.805A. At1kHz/340V/controller flux
+20%, nominal optimum actually worsens error8.971→9.244A; not
universal or source implementation. Original speed loop, measured
bus and current convention, timing and experiment are missing.
Evidence archive SHA-256
7fd33cc70d034c5387a37d67f6d8793cac825c2d5f5299c596ffbab1597c892b.

```sh
PYTHONPATH=src:. python -m benchmarks.ab8_jiang_load_constraint \
  --output-dir outputs/jiang-load
```

## Additional Le Tien source plateau observer comparison

Original Fig.7/8/9 and Table I: selected14 plateau windows across
seven joints; nominal Coulomb and viscous model agrees with the
visible green torque median under the coarse raster envelope in14
of14 windows. Red observer median is not an independent measured
friction truth. Source Fig.9 median absolute observer error smaller
in14 windows does not certify peaks or full dynamics. The 28
synthetic single-axis plateau cases (56000 steps) compare torque
measurement bias with matched ports, independent exponential
reference and port energy. No seven-axis controller, raw servo
timing, synchronized actual measurements or hardware acceptance.
Evidence SHA-256
36dbd9a23c923d96bcf6d47be1a225358fa762e6ea29dcb74345adbe0bbc8af7.

## Targeted generation and shared source-bound thermal witnesses

The classic roster can compile only the selected reviewed variants
without running unrelated simulations. This uses the same compiler,
source transcription, anchor and clock checks as the full classic
component gate; a source-blocked ID fails before creating output.
Generated-model receipt explicitly marks native/author reproduction
not executed; no full scientific or hardware acceptance is granted.

```sh
PYTHONPATH=src:. python -m benchmarks.paper_inventory --classic-generate 8.3 outputs/katz
```

TNN and OLTEM share a conditional source-form thermal-clock alias
witness. In a synthetic fast node, subframe current ripple invisible
at the half-second sample endpoints and mean can hide428.544J
of loss over120s and produce2.333K winding temperature difference.
Correct RMS heat reduces that winding discrepancy to .00331K,
but identical mean energy with early/late heating still yields
1.141K fast-junction difference. Exact elapsed-time hold handles
known unchanged inputs; unknown hidden changes can cause12.735K
error. Arbitrary single-Euler step rescale can be unstable.
2160 alias and900 gap rows were independently replayed. Not
trained source motor parameters, author dataset or actual clocks.

```sh
PYTHONPATH=src:. python -m benchmarks.ab8_thermal_clock_alias --output-dir outputs/thermal-clock-alias
```

Gierczyński actual official companion FEM S5 maps: both flux and
differential inductance sheets are available inside the supported
250A disk. In1860 complete cells and16740 interior points, separate
bilinear interpolants need not be derivatives of the same flux map.
Maximum component discrepancy325.957 microhenry and reciprocity
discrepancy133.216 microhenry. In 1440 conditional applied-voltage
periods plus refined integrations, independent flux-state inversion
and the exact bilinear flux Jacobian agree within4 microampere,
while the separate-L interpolant differs1.28533A. The native split-L
coarse integration versus refined reference also has residual;
failed coarse map-kink calculations are preserved. This is an
interpolation implementation witness, not source FEM error or
measured dynamic experiment. Source companion ZIP must be supplied,
SHA/workbook checked before run; no automatic data download.

```sh
PYTHONPATH=src:. python -m benchmarks.ab8_gier_flux_differential \
  --fem-supplement "$OEAL_GIERCZYNSKI_FEM_SUPPLEMENT" --output-dir outputs/gier-flux-differential
```

The fixed-cohort inventory additionally reads
`docs/fixed24-followup-ledger.json` to expose independently replayed
follow-up fingerprints and concise scoped outcomes without altering
the original four scientific gates. Shared TNN/OLTEM evidence is
one unique receipt even when linked to both paper identities.
Unknown or duplicate targets, malformed fingerprints, and spurious
scientific or hardware acceptance claims are rejected.

At the prior checkpoint, the fixed 24 cohort had 22 primary-paper scoped
followup entries (21 distinct evidence archives, as the thermal receipt
is shared). The formerly source-blocked Sun paper now has a verified final
issue PDF and independently checked narrow mathematical compiler witness.
The ledger therefore has 23 scoped entries and 22 distinct archive
fingerprints; the added Sun entry is mathematical, not a new complete
native controller. Original Round-2 four gates and their historical
source-blocked observations remain unchanged. Zhu is a survey rather
than an independent controller. No full paper reproduction or hardware
acceptance is granted. See [Sun exact-source math](paper-sun-source-math.md).

Wang RST 2DOF: all 52 native trajectories (153,207 records), four
result JSON files and replay logs matched under separate replay.
Across 1,536 latency cases and 320 parameter convention cases, all
160 controller-estimate perturbations remain stable; six actual
plant cases are unstable. The conditional 800 Hz 2DOF-2 +40% R,
-40% L actual plant has spectral radius 1.04776; 207 records were
retained before the declared 20 A stop. The source's perturbation
convention and source waveform are not fully established. This is
a conditional result, not proof of a publication error.

Zhu's published identification review informs six OEAL-specific
metadata contracts and 11 passing decision examples; these are
engineering rules, not verbatim prescriptions from the review.
An independently replayed 144-point equilibrium experiment
with exact rational normal equations on all 432 diagnostic rows
shows that a historically full-rank fit can have effectively
zero residual despite hidden parameter drift at all 72 identical
snapshots. Current-epoch rank rejects these. Fresh independent
excitation recovers a fit with holdout residual below 1.78e-15 V
instead of 0.46 V stale error. The known epoch labels, window and
conditioning cutoff are synthetic example choices; this is not
a dynamic online drift detector or actual hardware result.
The metadata gate trusts the caller's input flags, not independently
established method-specific provenance. Private archive fingerprint:
8f7f65f8df1467888e0f31276adfe7ad27b475ed48e7aeb88520ebe122ad3423.

Portable source-verified followups, using the exact locally available
PDFs (not fetched automatically):

```sh
PYTHONPATH=src:. python -m benchmarks.ab8_wrobel_intersample \
  --source-pdf "$OEAL_WROBEL_PDF" --output-dir outputs/wrobel-intersample
PYTHONPATH=src:. python -m benchmarks.ab8_yuan_speed_epoch \
  --source-pdf "$OEAL_YUAN_PDF" --output-dir outputs/yuan-speed-epoch
```

Wrobel has 162 constructed near-boundary shaft constraint cases
and 324 finite-grid ranking cases. Endpoint checking cannot
certify an intersample constraint; no claim about population
statistics or original hardware. Wrobel's legacy `summary.json.base`
is the historical reference base, not the execution checkout HEAD.
The five legacy files remain byte-compatible. Each new execution adds
`execution-provenance.json` with locally checked Git HEAD (or
`unknown`), whether the generator and native pinned inputs match that
HEAD, and exact source, generator, native and output SHA-256 values.
Both execution and `--verify-only` compare all five legacy files against
independently pinned archive SHA-256 values, not hashes learned from the
sidecar. Nonidentical results need a separate independently reviewed
evidence version. Verify-only from an identical checkout identity reads
without writing or rerunning. This is exact archived byte identity and
local checkout consistency, not signed proof of producer or scientific
acceptance.

Yuan severe mismatch: six source pins, 96 traces and corrected result
replayed (67,704 periods).
Conditional 100 ms versus 0.1 ms rotor ramp may lead to .0074 A
versus 4.40 A peak current error; a stale 100 us angle at 900 rpm
can cause about .11309 A true-frame error despite measured-frame
convergence. Exact author ramp and waveform remain open.

The classic roster is bound per source rather than by global set
coverage: raw reviewed PDF digest and each reviewed model identity
must match, derived transcription must embed that exact source
digest, and the actual model digest must match its transcription.
Source/model swaps, digest replacement and unsupported publication
gate assertions are rejected.

Gier static verification independently recomputes the supported
grid and each flux/inductance/derivative cell record, loop closure
and summary. In a preserved negative-only mutation, the old
verifier accepted all 16,740 static rows with physical fields
zeroed. The corrected verifier rejects them and accepts the exact
official FEM supplement plus original trace. Interpolation model
limits remain unchanged; no hardware claim.

Classic scope updates retain the earlier failed records and all
historical fingerprints in the versioned roster history:
* Gao 2003 PD: 56 runs / 336,000 ticks, with independently
  verified 33,600 decimated rows (maximum difference 1.375e-12).
  20 of 56 conditional cases match selected coarse transient and
  steady features; actual noise and normalized/physical bandwidth
  semantics remain open. The earlier LADRC damping failure persists.
* Han: 80 branches / 14,435 native held steps and 468 oracle ticks.
  For the declared h=r=1, target 2.5, the printed branch takes
  five steps and overshoots 4.22%; a feasible four-step rest-to-rest
  trajectory exists. This is a conditional counterexample. The
  exact source PDF was temporarily unavailable after an environment
  reset, then recovered from the prior authorized archive. A fresh
  strict source-bound portable CLI run matched all three recorded
  output files. The conditional experiment boundary is unchanged.
* Gao 2017: 16 x 500 native steps; six coarse Fig5b
  load-slope raster fits differ from the Table II parameter-derived
  fit under the chosen conditions. Signed instead of absolute
  load is a conditional nonpassive counterexample, not the
  published model. Original data/parameter pairing remain open.
* Kircanski: 4 conditional nonlinear-spring runs / 100,000 RK4
  steps, verified against independent integration. Source Fig12
  envelope does not match the chosen integral-of-stiffness
  interpretation. Unconfirmed stiffness scaling/pairings remain.
* Le Tien: selected green computed analytical curves, not raw
  experiment, inform the scoped figure comparison. Wensing:
  30,618 records correspond to 30,600 integration steps.

Lan's conditional analog sensor-filter and transport-delay
decomposition is reproducible with the existing source-bound
model and native solver:

```sh
PYTHONPATH=src:. python -m benchmarks.ab8_lan_filter_delay --output-dir outputs/lan-filter-delay
PYTHONPATH=src:. python -m benchmarks.ab8_lan_filter_delay --verify-only outputs/lan-filter-delay
```

60 sweep and 102 retuning cases, 36,000 samples across six
native traces, and all ten historical outputs match. The
conditional native/reference maximum gap is 3.52552e-9 A.
FRF phase slope alone does not identify sensor delay separately
from PWM transport; this is not a reproduction of the physical
instrument or author's real sampling chain.

### Portable Boglietti/Mejuto author numerical replay

Supply both exact PDFs locally; this optional benchmark normally uses SciPy,
Pillow, Poppler `pdftoppm` and `pdftotext` in addition to regular OEAL
requirements. It reads the related thesis Table 5.3 at runtime, rather than
bundling the source table, figures or PDFs. Source and code identity are
checked before a fresh output directory is created.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_boglietti_author_numeric \
  --source-pdf "$OEAL_BOGLIETTI_PDF" --related-pdf "$OEAL_MEJUTO_PDF" \
  --output-dir outputs/boglietti-author-numeric
PYTHONPATH=src:. python -m benchmarks.classic_boglietti_author_numeric \
  --source-pdf "$OEAL_BOGLIETTI_PDF" --related-pdf "$OEAL_MEJUTO_PDF" \
  --output-dir outputs/boglietti-author-numeric --verify-only
```

The verification command does not write to the evidence directory. It checks
source pins, the exact earlier four sealed outputs, and a direct Table 5.3
readback from the related PDF. The horizon-36 failure is checked independently
against its exact scalar RK4 oracle and the pinned native rerun. A different
numerical/raster-tool build producing non-identical results is rejected, not
accepted by resealing its manifest; it requires separate versioned independent
review. No source retrieval, hidden hardware runs or scientific promotion.

The Wrobel intersample replay preserves the exact five original derived
files, including the historical reference in `summary.base`. It now
adds a separate `execution-provenance.json` giving the locally checked
execution Git HEAD (or unknown), tracked-input match status, exact
source/generator/native pins and output hashes. The five historical
file hashes are independent constants, not supplied by an editable
summary or sidecar. A nonidentical run is rejected and requires a
separate versioned review; resealing edited numeric output is not a
verification. This is scoped numerical replay only.

```sh
PYTHONPATH=src:. python -m benchmarks.ab8_wrobel_intersample \
  --source-pdf "$OEAL_WROBEL_PDF" --output-dir outputs/wrobel-intersample --verify-only
```

### Portable Han TD reachability / differentiator replay

The independently reviewed seven-page 2009 source was recovered from the prior
authorized batch4 archive; exact PDF SHA-256 is
998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51.
Supply this file locally; no PDF or author data accompanies this benchmark.

PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_han_td_reachability --source-pdf "$OEAL_HAN_PDF" --output-dir outputs/han-td-reachability

Append --verify-only to validate an existing output directory without modifying
it. Both modes pin the actual native OEAL implementation and require exact
historical hashes for all three output files. Verify-only also reproduces them
in an isolated temporary directory. A different-byte numerical environment
requires separate versioned independent review. No full original experiment or
hardware/scientific admission; the finite-step counterexample and printed versus
dimensional branches are explicitly conditional and retained.

## Additional independently checked source evidence (separate scope)

The fixed24 primary ledger still contains 23 scoped entries and 22 distinct
primary archive fingerprints. Sun's conditional native fingerprint is a
separate field, not a replacement or additional primary count; the five
source mathematical models and all four historical gates remain unchanged.
See [Sun native followup limitations](paper-sun-source-math.md#separately-reviewed-conditional-native-followup).

Gier Eq13 supplemental numerical evidence fingerprint
`1938f1a682b491fe85b8de38aea9f9c2abe7fbe53e3e2ecb6569f1dc5e2a28c3`
(2,084 data points, 31,260 cells, 12,504 evaluations): average resistance
gives RMS 1.55007 rather than preceding 1.52457, but lowers worst error
to 4.866 from 7.003, with 1,424 pointwise improvements. After-resistance
RMS 2.23489, fixed 73 RMS 3.46615, bare 43.6 RMS 30.50403, retrospective
fit RMS 1.49988 incorporates lookahead and is not a valid online predictor.
Ten post-minus-pre resistance differences are nonpositive; this does not
mean negative resistance values. The actual pre/post current and acquisition
clock are missing. No publication or hardware admission. The earlier
official FEM S5 differential-interpolation archive
`244807aba1b2578a136acfeded941daeb7fa92b5ccbd83f066f7b3e4111ca646`
(1,860 cells/16,740 points and refined dynamic paths) and its inconsistent
independent interpolant witness are retained separately.

Classic Zhu and Howe 2000 (4.4, not the fixed24 identification review):
new narrowly checked source-plot evidence archive
`ec297bfed68904fd7211329c75fef1ff9a1f3cd3f272dae33266dff222814e29`.
With alpha0 frozen, the 12/4 and 6/4 anchors fail and are retained.
The 9/8 case contains 39 calibration, 30 waveform and nine peak points;
two peak comparisons are ambiguous and seven identified. This is source
plot evidence, not source FEM computation or hardware. Historical 12-case
72,000-step harmonic projection fingerprint remains
`95728784b845e48e5f0c779841ebb5eb0c3e2cb2392ddefae2b086ebe928dd77`.

### Reusable local source-evidence replay entry points

These optional benchmarks replay the separately reviewed, fixed historical
experiments above using the existing OEAL compiler and native components.
Supply authorized exact local files; they are not downloaded or distributed by
OEAL. The optional numerical environment must match the historical output bytes.
Use a trusted interpreter, dependencies and clean checkout/cache, with a private
output parent and no concurrent source mutation; these are evidence replay
checks, not attestation of an adversarial host. A nonidentical result is not
silently resealed or promoted. Use a fresh output directory for replay.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.gier_eq13_resistance \
  --source-pdf "$OEAL_GIER_PDF" --supplement "$OEAL_GIER_SUPPLEMENT" \
  --output-dir outputs/gier-eq13

PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_zhu_source_skew \
  --source-pdf "$OEAL_ZHU_PDF" --anchor-archive "$OEAL_ZHU_ANCHOR_ARCHIVE" \
  --output outputs/zhu-source-skew
```

Gier requires the exact official supplement ZIP and the optional `openpyxl`
reader. `--verify-only` independently replays into a temporary directory and
checks both original result hashes without changing the existing evidence.
Zhu requires the exact private, previously reviewed anchor/runner archive and
matching PDF raster/numerical dependencies. Its `--verify-only` checks the five
sealed result hashes without replay or rewriting. The 12/4 and 6/4 source-plot
failures, ambiguous 9/8 peaks and unreadable anchors remain evidence, not
acceptance. See [Katz's separate nonzero-contour replay](classic-katz-author-data.md#portable-nonzero-contour-replay)
for the third optional benchmark. All three preserve the distinction between
historical numerical evidence, original experiment reproduction and hardware.

The [Gier Fig.16 measurement-clock sequence](../benchmarks/gier_fig16_sequence.md)
complements the Eq13 source row audit with 306,795 native periods, actual
measurement-window identity and independent timing alternatives. The original
dynamic voltage waveform and hardware remain unavailable.
