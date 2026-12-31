# Sun VSINC conditional native held-voltage compensation

Existing fixed24 IEEE TIE 10.1109/TIE.2025.3552258, 2025 pp9866–9875.
Exact owner-authorized publisher PDF 6,566,355 bytes SHA
9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17.
Publisher rights restrict raw redistribution; source remains local.
Reuse previously admitted source-scoped Eq14 positive ESO, Eq19 future
prediction, Eq26 basis, Eq31/32 conditional scalar and all existing
model/plant hash pins. Regenerate and verify exact sealed scalar model
specifications only (not previous 15 native trajectories). The source
Eq25 originally denotes independent d/q distorted voltage terms;
reuse one scalar in both axes as an explicit conditional Eq32 hypothesis,
no actual implementation inferred. Prior source sign/coordinate ambiguity
and prior failed native branches remain separate. No source FFT image
decoding in this benchmark; a separate source audit handles that.

## Source and engineering assumptions

Table I R=.3Ω, Ld=Lq=.29mH, flux .1Wb, p16, J=.02kgm², bus311V,
10kHz, source α3500 and discrete observer pole .5; derived
β1=10000/s, β2=25e6/s². Source Fig7 400rpm/10Nm, Fig8 400rpm/13Nm
after load step. Here two **separate fixed-speed electrical cases** with
amplitude-invariant torque-derived q*=10/2.4 or13/2.4A, d*=0, not source
speed ramp/load dynamics. Prescribe true mechanical speed400rpm as
oracle, no mechanical integration or speed controller; initial q current
and warm-start ESO disturbance from matched ideal equilibrium. Rotor
initial electrical π/6. Fixed-speed native derivative via 8 RK4 substeps
under constant stationary αβ held input, independent exact rotating
dq complex RL+EMF local endpoint. One current sample per 100us, previous
issued voltage active through interval, computed new voltage for next
period. Common positive Eq14/dq observer receives available issued
voltage, not physical distorted voltage. Eq19 one-step command from
predicted current; source exact PWM/observer frame and epoch unresolved.
Compare conditional next boundary vs next midpoint inverse-Park angle
with each compensation branch matched to baseline for that convention.

Physical disturbance **hypothetical** 0.5V scalar (or zero counterfactual),
using Eq26 unscaled polarity basis w=2A sgn i, not ordinary Park scaling;
actual stationary voltage=limited issued−w*(0.5V) transformed at observed
left-epoch, held throughout interval. Constant scalar and polarity-held
average inverter perturbation, not source deadtime or PWM model. Source
Vdeadtime and exact polarity/actual voltage unknown. LPF input is previous
active nominal precomp/prelimit command transformed at current sample,
or explicitly previous limited issued command; updated exact discretized
first-order exponential LPF at assumed50/200/800Hz (not author cutoff).
v_est=(LPF−observed)/wd per prior Eq31/32 typed sign. Guard |wd|<.2 or .8
holds last valid clipped scalar (initial0); strict comparator stops before
new command at guard. Clamp scalar ±2V, both engineering choices, retain
clip/guard count. Apply same scalar to sampled w or predicted next-epoch
w from positive-Eq14 current prediction; latter is not original Eq32
timing assertion. Oracle scalar .5 only (still sampled-basis delay),
not exact disturbance cancellation. Compare new command basis vector
(including selected transform epoch) against actually observed next
physical basis only after integration; mismatch is geometric, not proof
of incorrect current sign. Existing linear circular SVPWM cap311/√3,
count applied circle exceedances separately. Conditional15A endpoint
guard retains stops, no source hardware protection claim.

## Metric aperture and observed results

Electrical frequency106.6667Hz, 750 warmup ticks,1500 left-end primary
samples (16 exact electrical cycles). Phase-A from inverse amplitude
invariant Park/Clarke; real FFT harmonic bins h*16, THD2–20 and order
limit2–46 (46 below Nyquist), neither claimed author THD convention.
Independent direct same-bin complex projection. 937/938 prefixes of
primary window are noncoherent (9.99467/10.00533 cycles); nearest-bin
harmonic index h*10 gives106.723586/106.609808Hz, report THD2–20
separately; these are not exact physical harmonic amplitudes or source
FFT window. Start-of-tick dq tracking vector RMS distinct from phase THD.
LPF estimate metrics are newly computed **next-command** values indexed
at each sample (not same-interval physical voltage). No raw trace output.

19 branches, 18 complete ×2250 =40,500 holds/324,000 native RK4 substeps,
strict first wd guard stops before hold, no accepted peak/reference
reported. Independent stationary local max9.0674e−9A; source compiler
observer/command/comp/basis independent arithmetic. All completed runs
no commanded cap or applied circle exceed events; max current <8.521A.

10Nm matched ESO-start RMS .302449A / THD2:20=6.5922%. VSINC50/200/800Hz
RMS1.435805/1.631917/.783922A, THD21.32894/29.3534/10.33098%; .8 wide
guard15.50364% still worse. Matched midpoint ESO .875042A/6.54124%
versus midpoint VSINC50 1.768443A/16.66521%. Issued LPF input and predicted
basis also worse. Sampled-basis scalar oracle .5V decreases THD4.49806%
but raises RMS.716831A. Zero-distortion ESO and conditional VSINC settle
near numerical zero residual despite initial transient; not source
experimental data. Separate13Nm matched ESO .31314A/4.90033%; VSINC50/
200 rises to1.494145/1.722665A and16.96073/22.58695%; oracle .720334A/
3.78182%. Preserve adverse tradeoffs, not source authors' implementation
failure; actual gains/filter/timing/voltage disturbances and full
original controller/hardware acceptance unresolved.

## Run

Absolute canonical separate PDF/output, trusted nonconcurrent workspace.
Exact source/model/implementation hash before run, no overwrite, exclusive
stage full-write/fsync/link and cleanup; verify-only exact replay.
No hostile concurrent/power-loss guarantee. Derived aggregate only.

```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.sun_vsinc_native_scope \
 --pdf /authorized/source.pdf --output /private/fresh.json
# --verify-only replays exact result.
OEAL_SUN_VSINC_PDF=/authorized/source.pdf OEAL_SUN_VSINC_RESULT=/private/fresh.json \
 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m unittest tests.test_sun_vsinc_native_scope
```
