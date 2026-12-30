# Sun source-scoped HFI carrier timing and conditional native phase/current feedback

Existing DOI [10.3390/electronics15163526](https://doi.org/10.3390/electronics15163526),
Yaoyao Sun et al., *Observer Pre-Synchronization for Smooth Transition in Wide-Speed-Range
Sensorless Control of IPMSM Drives*, Electronics 15(16),3526, 2026.
Exact updated 11 Aug publisher version of record 19 pages, CC BY4, 6,149,940 bytes,
SHA-256 5e167706a23a14ea97c965e34aa5ce8447611bbd4ac535d12975c4d2ac87165a.
Original source URL
https://mdpi-res.com/d_attachment/electronics/electronics-15-03526/article_deploy/electronics-15-03526-v2.pdf.
Keep prior `frontier_sun_presync` geometry, actual Fig12/13 display and ideal HFI
proxy/pre-synchronization observer transition witness intact. Here new Eq5–12
actual native alternating injection/position feedback, not complete transition/HFI
author reproduction.

## Exact source and assumptions

Source Tables1/2, Section2 and Section5: R=3.69 Ω, Ld=9.141 mH, Lq=13.742 mH,
ψ=.034 Wb, p=5; 70 V DC link, 10 kHz current control/sample, 5 kHz HFI,
±20 V square-wave pulsating d-axis voltage, source 20 V=.5pu using its chosen
voltage normalization, not an exact statement about 70/sqrt(3). Source
60 rpm low speed, +60/-60 rpm reversal, transition lower boundary120 rpm.
Source HFI PI Kp=60 Ki=2000, current PI .1/.0875, per-unit bases 1200 rpm
and 30 A, are **normalized discrete coefficients**; actual normalization of
phase detector/voltage and integrator update/limit are not bound, so do not
turn these into physical continuous gains. **HF inductance distinction:** Eq4/8 use high-frequency incremental
Ldh/Lqh, whereas Table1 reports generic d/q-axis Ld/Lq. No separate measured HF
incremental inductances or HF position-error slope were recovered. This
conditional branch identifies Ldh=Ld and Lqh=Lq solely for the ideal Eq8
slope/native constant-inductance model; .0732552 A/rad is derived, not an
author measured HF slope. Source actual high-/low-frequency
current separation is carrier-based and explicitly no cutoff. Eq9 HPF is a
general possibility, not an author-filter implementation. Exact carrier
algebra, post-demodulator LPF, current/voltage timing, actual switching/
deadtime/ADC and raw measurements not obtained. Source Fig7 text states
steady-state angle error within3° at 60 rpm; not raw measurement or RMS.
The author 0.4 A electronic-load change is not a dq reference.

Conditional ideal native average PMSM: fixed known mechanical speed, no
speed-loop or mechanical dynamics; conditional dq current reference 0/1→2A,
100 Hz PI with decoupling and pair-average fundamental current at the
approximate midpoint epoch, ample current signaled axis limits not author
coefficients. A 20V stationary carrier command is added to the estimated
d-axis each 100µs with alternating sign. Reserve full injection amplitude
by limiting fundamental voltage to 70/sqrt(3)−20 V; this is a declared
circular SVPWM feasibility condition, not actual PWM modulation.
Conditional two-sample current carrier separator:
h[k]=(i[k]−i[k−1])/2, g[k]=(i[k]+i[k−1])/2; source Eq10 difference
between consecutive extracted HF samples, Eq11 multiply by previously
held sign, Eq12 phase projection. Compiled source-anchored scalar arithmetic,
mean and HF outputs actually feed back; independent direct vector calculation.
Post-demodulation single-pole LPF 300, 50 Hz or bypass is conditional;
separator has no cutoff. Predictor known speed plus conditional normalized
phase-correction PI Kp=80/s, Ki=1000/s², angular integrator clip±100rad/s.
Source PI units/clock not inferred, initial angle error declared. Skip the
initial incomplete HF increment. Causal actual applied sign used once the
period completes, not sign newly issued next period. Native fixed-speed
electrical RHS/RK4 (4 substeps per hold) against independent augmented
rotating-frame exact matrix exponential under same issued stationary command,
no shared RHS or transform. All results bounded, no external author code.

## Independent saliency math and adverse cases

Ideal frozen-angle Eq8 increment from stationary rotated inverse inductance,
independent phase detector projection vs analytic
ε=(Vinj Ts/2)(1/Ld−1/Lq) sin(2*(theta_est−theta_true)).
1083 angle/sector conditions; agreement4.1634e-17 A. Small-signal slope
.07325521980060731 A/rad with source motor. Zero detector at aligned,
anti-aligned and quadrature angles; nonsalient motor zero directional
information. Opposed polarity and opposed loop direction tested separately;
equivalent sign inversion in this linear polarity stage and symmetric LPF.
Guard no injection, nonsalient counterfactual, or injection exceeds
hypothetical 12V bus circular limit before any native period.

Reviewed result SHA-256
16589ccf689fbcebb1d52277fed4b240c52e4e044ac6bf01b9db1aa238323479.
10×2500 complete native periods/100000 RK4 substeps, 3 rejected pre-run,
max independent native5.9012e-11 A, compiled stage difference1.388e-17 A.
Maximum total voltage commanded28.25694V within assumed bus linear circle;
no fundamental PI or phase integrator clips. Note no claim actual PWM
switching/ripple/ADC. All tail metrics last500 periods; true dq tracking
uses midpoint pair-average current, not instantaneous HF peak. At60rpm
aligned+15/-15° initial and 300Hz post-demod LPF final angle RMS
3.49773/3.18873°, 120rpm 6.86787°, -60rpm3.18497°. Bypass .86777°
and 50Hz18.77129°. These are different assumptions/statistics from source
reported *maximum* steady-state3°; no author error conclusion or universal
filter recommendation. Next-sign and opposed-loop branches lock at93.17919°
and reproduce same control trajectory, q tracking2.11090A RMS. 179° initial
retains176.66605° RMS (saliency polarity ambiguity), almost-zero phase detector
3.5115e-5A RMS but q tracking3.99661A RMS; near-zero detector is not evidence
of correct magnetic polarity. Initial90° zero ideal slope location but actual
native conditional perturbations move it toward 4.92402° tail RMS; not a
guarantee of robust quadrature startup. Source pre-synchronization and observer
fusion not included.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.sun_hfi_carrier_loop \
  --pdf "$ABS_LOCAL_PDF" --output "$ABS_FRESH_JSON"
OEAL_SUN_HFI_PDF="$ABS_LOCAL_PDF" OEAL_SUN_HFI_RESULT="$ABS_FRESH_JSON" \
  PYTHONPATH=src:.:tests OPENBLAS_NUM_THREADS=1 python -m unittest discover \
  -s tests -p test_sun_hfi_carrier_loop.py
```
Exact source/core hash checks before numerical work; NumPy only. No
source raw files/images included. All negative PDF tests mutate private temp
copies and reverify original digest after tests. Output atomic exclusive.
No author source hardware, original controller, or scientific acceptance.
