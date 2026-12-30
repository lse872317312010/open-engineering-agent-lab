# Qu et al. 2026 double-loop position feedback for joint vibration suppression

Source: [Sensors 26(4)1244](https://doi.org/10.3390/s26041244);
Yunfei Qu, Changhua Xu, Xin Zhang, Zhen Li, Hong Wang, 14 February 2026,
Inovance and HIT Shenzhen. Exact 15-page public publisher version:
https://mdpi-res.com/d_attachment/sensors/sensors-26-01244/article_deploy/sensors-26-01244.pdf
(4,178,929 bytes, SHA256 439fe7f6db8f83e51c4bb6d3ff079aa3869cf488d58a46b757bfddc7097299d7).
Article explicitly withholds raw data for commercial confidentiality; no contact
or restricted data acquisition. Source PDF/images not included.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_qu_double_position --pdf /authorized/source.pdf --output /local/result.json
OEAL_QU_PDF=/authorized/source.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_frontier_qu_double_position.py
```

Source pin checks exact bytes and Table 1 numerical text (Poppler pdftotext).
SciPy needed only for actual source run. Table 1: Jm=7.17e−5 kg m²,
Jl=7.31 kg m², Ks=50,000 Nm/rad, N=81, Kt=1.6 Nm/A, cascade
kp=32, kvp=20, kvi=80, filter T=.1 s, solver step 1/16,000 s.
Source Fig.6 data-cursor labels: semi 10.9215 Hz, −17.1958 amplitude dB;
full 13.5442 Hz, +11.9881 dB. These are source display labels (no raw
frequency response or units normalization), not a fitted source curve.

Eq.1–4 direct one-coordinate inertia model does not explicitly carry N.
With physical motor/load coordinates (source Table 1 ratio) OEAL native
lossless joint reflects shaft reaction by 1/N and computes deflection
θm/N−θl. Source experiment 200 rpm motor, approx 2.4691 rpm load:
200/81=2.4691358 rpm, native geared strain rate zero at this rigid velocity
pair; literal unreflected rate 20.68538 rad/s. Eq.4 antiresonance
13.16274Hz (82.70396 rad/s) in either calculation; resonance 4202.8867Hz
literal unreflected vs 53.53077Hz reflected. The antiresonance must not be
called the same as the source closed-loop peak; the source notch center
74.7699 rad/s is likewise not identical to the open mechanical antiresonance.

Compare five explicit gain/frame hypotheses: motor-equivalent speed/angle
feedback with gains interpreted as torque directly or current times Kt;
physical output-side position/speed feedback with the same two gain
interpretations; literal ratio-one with unreflected Table1 values
(negative diagnostic). In all physical branches, load angle is scaled
into the same coordinates as the rotor angle before Eq.5–6 blending.
Use source semi, full and T=.1s complementary feedback filters; direct
plant torque disturbance injection and zero commanded position. Physical
load speed output versus rotor-equivalent load speed differ by N, hence
both amplitude conventions retained. No author-specific hidden unit
normalization inferred. Omit unspecified current-loop dynamics, backlash/
transmission-error realization, damping/friction, saturation and LESO.
This is a source-scoped linear submodel, not the paper's complete
nonlinear simulation. Frequency-response resolvent of unstable branches
is only a formal transfer, not attainable stable steady sinusoidal output.

Actual 15 native RHS state matrix probes vs independently derived matrices.
Six output-coordinate branches use 4000 native RK4 steps each at source
nominal step, small normalized modal perturbation, 0.25 s, independent
matrix exponential and modal projection reference. This is not the source
trajectory or source ode3 execution. Also evaluate the third-order RK
stability polynomial analytically for the conditional matrices at source
step; high-gain motor-coordinate and literal unreflected branches are too
stiff for that nominal step and are not evolved. No claim of actual
Simulink scheduler or stability from a frozen linear numerical system.

The output-coordinate torque branch reproduces the *qualitative*
semi-stable/full-unstable/blend-stable distinction, but semi/formal full
peak 11.84387/13.08833 Hz and −15.84313/+8.02160 dB (physical load speed)
do not align to Fig.6 labels. Kt-current branch also differs (12.43283/
13.36027 Hz, −16.20733/−13.70682 dB). Native mode growth factors in full
feedback 1.21343/4.25689 over .25 s; blend decays .36888/.36851. Other
conventions do not establish source agreement. Preserve the discrepancy;
no fitted gain or inferred author implementation.

Eq.12 notch center two ordered damping hypotheses from source depth/width
2.5 & 10: denominator10/numerator2.5 gives −12.0412 dB, reverse +12.0412 dB.
Source Eq.7 describes motor speed as output yet assigns torque gain 1/Jm to
a second derivative, whereas Eq.1 gives a first-order motor acceleration
equation (speed has relative degree one from motor torque). Source input/state
definition or differentiation operation requires clarification. Do not
instantiate a full claimed LESO or claim the author's 84.4% suppression
result from this linear slice. Original raw data and complete hardware
validation remain absent; no author error or physical safety claim.
