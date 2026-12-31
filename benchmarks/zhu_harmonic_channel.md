# Zhu 2026: frozen harmonic-channel discriminator

Official VOR HTML (rechecked): https://www.mdpi.com/1996-1073/19/23/5925,
DOI 10.3390/en19235925, §2.2 Eq3–5; §3.1 Eq10/13; §3.2 Eq21–23;
§4.1–4.3. PDF binary not acquired. The prior technical transcription and
runner are pinned by digest. Source §4.1 defines the correlation as
E[XXᵀ], then states a maximum eigenvalue (1+sqrt(2))/4=.60355 for its
basis, and separately divides the effective step by basis energy.
Literal decomposer X=[1,cos,sin] cannot have a raw second-moment maximum
below 1 (DC coordinate Rayleigh quotient); for coherent windows it has
eigenvalues .5,.5,1 while Y=[cos,sin] has .5,.5. For X divided by sqrt(2),
values are .25,.25,.5; this is not the separately printed raw covariance.
A centered, weighted, differently normalized X or Y are alternative
interpretations; no author covariance samples or weighting supplied.
Thus the literal expression needs disambiguation, not a determination
of author error or adaptive coupled stability.

Source clock 100 µs, dead time 2 µs, speeds 50/100/250 rpm with electrical
sixth frequencies 20/40/100 Hz. Source speed transitions at 1/1.5s; load
.32 Nm at .5s and .64 Nm at 1s. The old separate 0.4s, fixed .64 Nm
conditions span 8/16/40 periods and are not source experiments.
At 250rpm Table3 is peak-to-peak 1.1/.5/.2 A; at 100rpm Table4 is sixth
harmonic amplitude .21/.168/.075 A. The source does not identify an
exact axis/norm/FFT aperture in prose; these cannot be compared to the
old terminal vector RMS or treated as identical metrics. Printed ratios
give 81.8% and 64.3% reductions independently. No raw author waveform.

Isolated frozen linear perturbation of old ESO with externally issued
compensation, no adaptation. Four *complex* states current, ESO current,
ESO disturbance, prior issued voltage. The prior voltage can be passed
as issued or reprojected at the observation epoch; its held stationary
value is transformed at the endpoint, two electrical steps after issue.
Solve the discrete resolvent at ±6ωe, independently eliminate observer
and voltage states by scalar algebra; check exact periodic-state
closure and eigenvalues. Small positive real gains at all three speeds,
not a sign reversal, with absolute gain generally lower at low speed.
This is a plausible slower correction mechanism only, not proof of the
old nonlinear degradation mechanism or an author stability conclusion.

Nine new single native holds (36 RK4 substeps) isolate the initial
current and prior issued voltage ports against the analytic ZOH
coefficients, no old trajectory replay. Eq3 nominal ideal-device
assumption (zero drop and unequal delay contributions omitted), 310V
×2µs/100µs=6.2V, Eq4 δ=0 d/q amplitudes 2.70654/.45109V, versus old
synthetic 1/.2V (different phases as well). Actual devices, switching
and polarity around zero current unknown. No new controller trajectory,
parameter fitting, full source numerical reproduction or hardware.

Run: `PYTHONPATH=src:. python -m benchmarks.zhu_harmonic_channel`
