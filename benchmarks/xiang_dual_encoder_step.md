# Xiang dual encoder Fig13 source vector and conditional step gate

Existing joint paper DOI 10.3390/app15052548, Appl. Sci. 2025 15(5),2548,
exact publisher version 19 pages, 4,471,704 bytes SHA-256
`2799b27617e29d88c50a7c86d107fc6dc8b44cbe13f1149e2d521cc7d8af0d10`.
Not the fixed24 Xiang inverter paper. Prior Fig11/free-mode/serial-clock
scope remains. Fig13 p16 shows 300 rpm reference step, 400–1000 on axes
labelled Time (5ms), Speed (rpm). Caption specifies k1=.8,.7,.6,.5 and
k2=1−k1, Vkp=15, Vki=.001, Ckp=.42, Cki=.2. Body §8.4 instead Vkp=4 and
k1=k2=.5; p17 attributes Fig13c to k1=.7, caption .6. Preserve both. Source
text describes a pink setpoint, exact PDF vector stroke for setting is black.

## Original vector display, no raw samples

Read PDF page16 vector paths only after exact PDF/runtime guard. The four
command paths (each three segments), motor blue and reducer red paths are
identified by path indices, colors, and exact segment counts. No rasterization,
source path coordinates, original plot, raw data, or reconstructed waveform
are output or distributed. Source display 300 rpm plateau and zero setting
anchor vertical calibration; plot x start/end correspond to 400/1000 ticks
=3s. Crossings computed from actual line-segment intersections at 10/50/90%
with a conservative declared ±1.2pt x/y aperture (source stroke widths about
1.02–1.08pt and tick calibration) plus ±2.5ms time tick, relative to finite
setpoint transition x interval. This is a graphical sensitivity interval,
not statistical confidence, raw sample timing, or guaranteed complete data.
Last fixed 0.5s displayed window extrema use actual clipped vector segments
and vertical aperture; x-window uncertainty is not separately propagated.
All 4 motor 90% upper limits earlier than reducer lower limit. Reducer 90%
intervals .591–.721, .530–.619, .443–.521 and .370–.447s by caption order.
Tail peak-to-peak lower bounds all zero; upper about 13.045,12.604,11.864,
14.779rpm. This display cannot establish a robust .7/.3 optimal ranking.

## Conditional transfer chain and native model

Eq2/3 PI explicitly use time constants, but experiment prints Vki/Cki. Keep
literal time-constant and independent integral-gain interpretations. Source
Eq4 inverter first-order lags Tpwm=100µs and Tdt=2µs; Eq5 R=.00125Ω,
Lq=.0002H neglects rotating voltage/BEMF. Eq7–9 J1=2.46e−4, J2=1.15e−3
kg·m², Ks=394Nm/rad, dual speed weights per Eq14; source explicitly reflects
reducer speed to motor side, no ratio supplied. Model uses existing ratio-one
OEAL mechanical projection `joint_rhs`, no separate mechanical solver.
Eq10/12 current sampling/filter100/600µs and speed100/500µs are source
first-order lags, not exact firmware pure delays. Qt/Qv/power gain=1 per table.
Speed mode, no position loop. Torque constant 100 has printed unit `0`;
actual physical torque/current normalization unknown. Fixed dimensionless
conditional factors {1,.01,.0001,.00001} multiply that numeric torque
mapping only, never assert a unit or choose by original curve fit. No source
friction, actual bus, current clamp, load, or initial prehistory supplied;
conditional zero initial state/zero friction/load and unsaturated continuous
voltage/current apply. The conditional torque port is not a physical motor
admission and no author instability/measurement error is inferred.

40 hypothesis matrices (four caption pairs and one body pair, two PI
interpretations, four factors) independently expanded and checked with
native RHS basis probes. 33 unstable continuous cases reject before time
integration, 2 stable pole-only cases, 5 stable final-factor integral-gain
cases run native first 50ms at 2µs and 1µs (375000 genuine RK4 steps).
The source 100µs PWM period is not a specified integration step; its RK4
stability polynomial rejects all 40 due to source 2µs lag. Refined native
integration is not original sample/PWM execution. Full 3s independent
augmented matrix exponential is sampled at 5ms, **not** 3s native replay.
Reference rise brackets first sampled crossing (earlier between-grid
crossings cannot be excluded). Compare to vector crossing intervals only
for caption cases; body parameters not falsely attached to a figure. Late
reference samples restricted to the uncertain source last-window union,
not identical time windows or measured extrema. Only 6/24 original-source
crossing intervals overlap the conditional reference (motor 6/12, reducer
0/12); reference 90% near .205–.22s for both motor/reducer, versus distinct
source rise intervals. This mismatch is retained, not calibrated away.
Native vs independent maximum mixed-coordinate numerical parity ~2.54e−9
and terminal ~1.80e−9 is not a physical norm or author error. Full source
model, controller, paper scientific or hardware acceptance remain false.

## Repeat

```
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.xiang_dual_encoder_step \
 --pdf /authorized/exact.pdf --output /canonical/fresh-private-result.json
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.xiang_dual_encoder_step \
 --pdf /authorized/exact.pdf --output /canonical/existing-private-result.json --verify-only
OEAL_XIANG_STEP_PDF=/authorized/exact.pdf OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_xiang_dual_encoder_step.py
```

Optional SciPy for independent exponential reference, PyMuPDF for vector
reader; minimal tests retain source-byte and matrix checks, explicitly skip
only missing optional gates. One BLAS thread in recorded run, no promise of
byte match across numerical library versions. Output uses existing reviewed
Qu canonical no-follow dirfd protocol, source-local path rejected, fresh
exclusive atomic publication and exact verify-only; assumes trusted
operator-local nonconcurrent workspace (not adversarial concurrent rename
proof). No overwrite or publication of partial content.
