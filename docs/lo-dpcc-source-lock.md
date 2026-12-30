# LO-DPCC exact publisher source, signed port and observer timing

Existing paper DOI [10.2528/PIERB26011701](https://doi.org/10.2528/PIERB26011701),
Wang and Zhu, PIER B 117 (2026) pp59–77, exact 19-page VOR
5,830,391 bytes SHA e5cd523b3fa97a76024b9f8a9e21184149df55f17adba8032e502f9ae9c58536.
Direct publisher PDF is free to read; no specific CC license verified;
keep PDF/extracted text private and do not redistribute source.
The raw text extraction (pdftotext -raw -enc UTF-8) is 75,038 bytes,
SHA dacc9e480878a305c14707d42e09e088674064e964d92ce73332f0ec6e3d4772.
Exact source text Eq3/4, 5/6/8/9, 22/25/26, 28/31/32 and Table4
locked. Existing frontier_delay_audit compiler and prior 21 trajectories
remain unchanged; no old trajectory rerun.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.lo_dpcc_source_lock \
 --pdf /authorized/exact.pdf --out /private/fresh.json
# --verify-only replays and compares the exact aggregate.
```

## Sign and energy port

Table4 SPMSM R=1.02Ω, Ld=Lq=.59mH, psi=.0083Wb, p=4,
J=1.85e-5kgm², 24V, 100µs current/observer, 500Hz LO and
125Hz current bandwidth. Eq3 prints negative d- and q-axis cross
voltage terms. Native amplitude-invariant PMSM has negative d and
positive q cross voltage. Under Eq3's same torque convention and
positive omega, the literal requested steady voltage has power
balance residual -3 omega_e L id iq; the native physical branch has
zero. This is a conditional source-equation comparison, not the
author's actual transforms or firmware. Nonzero id is an isolated
port diagnostic, not the source speed-controller request id*=0.

Three source speed points 0/800/3000rpm. Four independent current
points (1,2),(-1,2),(0,2),(1,0)A × literal and physical port = 24
fixed-speed 100µs dq holds, 8 native RK4 substeps each, 192 total.
All within ideal 24V SVM voltage circle. Existing native RHS/hold
versus independent exact complex RL constant-dq-voltage solution.
At 3000rpm |id|=1,iq=2: literal claimed steady residual magnitude
4.448495W and actual native current endpoint excursion .230221A.
Physical steady branch unchanged; actual native power balance
residual ≤5.33e−15W and independent exact-hold endpoint difference
≤9.14e−10A. No original current trace or hardware claim.

## Observer and reachable-step source algebra

From Eq3 literal A symmetric off-diagonal vs physical A skew.
Euler A=I+T A_cont, B=T/L. For Eq6 L=A−zo I, C=I, additive
prediction correction gives A−L=zo I, but Eq5a then Eq5b (correction
before propagation) gives A(I−L)=(1+zo)A−A². Compare an inverse-map
candidate G=I−zo A⁻¹, not alleged author gain. Source zo=.730402691,
actual literal correction-map spectral radii .740903–.762974 in
these three speeds/two A conventions, not exact zo and also not a
claim of instability. Independent complex eigen/polynomial and direct
matrix inverse checks. Reuse the previously compiled lo-delay IR
with externally selected gain and A, 24 mathematical conditional
source-epoch cases (3 speed ×2 sign ×2 correction ×2 pole), no new
dynamic closed-loop trajectory. Same-model predicted error follows
the Eq32 pole for held r; true error includes prediction error.
Source lambda=.924465250 at 125Hz; strict 0 comparator.

Eq5b prose calls u(k−1) voltage applied in (k−1)→k, whereas Eq28
states it affects sample k+1 and the computed u(k) first affects
k+2. Use explicit Eq28/32 command queue as the conditional
interpretation; actual firmware unknown. Synthetic pending and new
commands differ. Wrong current-interval application changes sampled
prediction by up to .321941A. Model net voltage differs from
terminal voltage: for the physical SPMSM, restore q EMF omega_e psi;
plugging terminal into net model gives up to 1.767811A at rated speed.
This is an algebraic witness under fixed-speed Euler assumptions,
not a measured delay or switching waveform.

Additional distinct oracle reference edge: Eq26/32 distinguish
r(k+1),r(k+2), while existing IR accepts a single held reference.
Hypothetical .2A q-reference change between epochs gives
lambda*.2=.184893A and 1.090869V difference when the later reference
is reused at both epochs; strict-deadbeat negative comparator is
zero. Future reference supplied by oracle for this calculation;
neither source actual update alignment nor availability of a
future reference asserted. No full speed controller reconstruction.

Table4 rated current 4A is not marked peak or RMS; Ke 4.3Vrms/krpm
not marked line or phase. Only explicit conditional alternatives:
4A interpreted peak, 4A RMS converted to peak, or 0.20Nm via Eq17
give requested id=0 steady voltage at 800/3000rpm. At 3000rpm
14.810/16.734/14.828V respectively exceed ideal 13.856V SVM;
800rpm all feasible. Conditional phase/line RMS Ke from psi are
2.458/4.258V/krpm. No inferred actual nameplate convention or claim
all rated quantities hold simultaneously, no field weakening or
author-error conclusion. No new scientific/hardware acceptance.
