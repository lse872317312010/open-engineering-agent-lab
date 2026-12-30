# Sun et al. active-damping digital current controller (AAM)

Existing metadata-only DOI 10.1109/TTE.2026.3722504. Strathprints item 97221
(updated 30 Dec 2026 03:14) final journal citation IEEE TTE 12(6), 9882–9894,
Dec 2026. Official accepted author manuscript (not version of record):
https://strathprints.strath.ac.uk/97221/7/Sun-etal-IEEE-TTE-2026-Discrete-current-controller-with-accurate-digital-delay-compensation.pdf
CC BY4 per institutional Pure record. Exact 13 pages, 19,104,791 bytes,
SHA70bf8f24467f83695baa55321ea4359e5658a0d7bcad6e2c6c095ad827ca4c86.
Strict generic input rejects 52 control glyphs on pages3–8, exact 68,390 raw
UTF8 bytes SHAacc340fe652c348262d45d0fd8c9c3445959be7765de36ec2f5faec212977587.
Do not sanitize nor override. Source manuscript cover and DOI exact; source
figures have unreadable text in rendering; use textual reported numbers,
not invented trace. No raw source redistribution or canonical catalog admission.

## Algebra and independent physical reference

Source Table I R=.6Ω, Ld=Lq=.0018H, flux=.15Wb, p=2, Ts=100µs,
DT2.5µs; SSSUB one-period computational delay and half-period modulation
approximation. Fixed 300 rpm specified for Fig9 sinusoid/disturbance test;
Fig8 step speed unreported. Conditional fixed 300 rpm for all native cases.
Source rated voltage, bus, actual measured waveform, gains of antiwindup,
load disturbance forcing amplitude and code are unavailable. Use ideal
stationary voltage hold without switching/deadtime, no claimed source
hardware or PI saturation handling. Assumed 8V cap is an infeasible nominal
back-EMF negative, not source bus; no invented antiwindup.

Eq3 physical isotropic synchronous hold: E=exp[−(R/L+jω)Ts],
F=(1−exp(−R Ts/L))/R exp(−2jωTs), and continuous PM back-EMF integral.
Literal Eq4 positive-exponential matrix integral gives different F, even
at zero speed; do not silently repair. Eq6 first-order approximation
checks separately. 8 actual one-step native RK4 basis holds (0/300/1500/3000rpm)
versus independent exact complex solution; physical error ≤4.28e−9 A,
printed Eq4 F differs .001852–.002545 A/V. The native reference does not
imply exact source discretization.

Eq7 algebra: from Gp1=F1/[z(z−E1)] and feedback H, ordinary scalar identity
Gp1/(1+Gp1H)=F1/[z(z−E1)+F1H]. Printed polynomial adds H directly,
although source H is resistance Ω. At 0/300/1500 rpm across 6 frequencies,
physical identity error ≤3.15e−17 A/V, printed without F1H difference
up to .147045 A/V. In pre-rotated voltage domain G=Ts/L, dimensionless
feedback GH. Source Eq21 factorized denominator (z−1)(z+m), m=αTs,
with literal and normalized alternatives explicitly distinguished.
For dimensionally consistent candidate inverse shape
C=αL[z²+z(−E1+GH)]/[(z−1)(z+m)], independent direct recurrence and
partial fractions with previous errors match ≤6.56e−14 V. Printed Eq22
integrator has JωTs rather than JωL (units issue) and Eq23 updates I/LP
from present error instead of delay implied by 1/(z−1),1/(z+m).
Literal present-error and printed coefficient differ up to8.3811 V.
Retain printed H as separate explicit negative; no claim of source author
code error. Source predictor Eq15 interpreted causally with previous issued
voltage, current BEMF and prior predicted state; normalized pre-rotated
model uses G, literal H branch includes original F1 rotation, not an assumed
source decision. Oracle physical predictor and removed-predictor alternatives
separate. No gain retuning. Command/current units all SI apart from source α
labels deliberately examined as s^-1 or 2π×Hz.

## Comparative numerical evidence

Eq19/20 formal closed-loop transfer functions: α=2π×500/783 labels give
−3dB cutoffs1121.55/1121.61 Hz, not nominal 500 Hz; at 500Hz formal
ratios .958904/.910801. α literal 500/783 s^-1 gives cutoff86.317/129.840Hz
and ratios.170317/.252248. High labels800/1070 Hz times2π give cutoffs
1994.916/1997.751Hz. Source Fig9 says three methods around0.707 at 500Hz;
that result is not obtained from literal source transfer functions or these
conditional native assumptions, not evidence of what author code actually uses.

28 conditional cases: 500 planned ticks each; 25 complete, three stopped
(12,625 actual holds, 50,500 RK4 substeps). Source 1→3A step after 10ms
warm and 500Hz conditional sine center2A amplitude1A (source amplitude not
specified). Native current loop uses previous issued dq voltage and actual
angle epoch to form stationary αβ hold. Exact analytical reference at each
identical held input/state, not independent entire closed loop. Maximum local
error ≤9.16e−10A including failed branches. Source Fig8 low DPI/DPIA/PIL
reported settling1.1/.9/.7ms; our explicit 2% step band .6/.9/.7ms and
overshoots1.94/2.78/.026%. High DPI/DPIA source9/13% versus conditional
24.61/25.76%; PIL1.19%. Source settling definition unknown. Literal PIL update
10.10% overshoot/1.5ms; predictor removed21.42%/3.9ms, literal H stops4 ticks.
Source α=Ts^-1 condition theoretical pure two-period delay, native consistent
candidate 2.869% overshoot and6ms (physical and approximate pole cancellation
not identical to theoretical). Controller L estimate2× DPIA/PIL stop103/18,
0.5× overshoot25/24.31%, R estimate .5/2 branches retained. Artificial 8V
cap cannot reach q reference, no antiwindup invented. All guards are witness
limits, not physical current-protection design. No source hardware/scientific
acceptance, no actual raw simulation or source test-equipment reproduction.

```sh
PYTHONPATH=src:. python -m benchmarks.sun_active_delay_aam \
 --pdf /operator/authorized/aam.pdf --output /operator/new/result.json
```
