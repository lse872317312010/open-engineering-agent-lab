# Wensing classic Fig11 force rise time and single-mode holdout

Exact authorized author-proof [DOI 10.1109/TRO.2016.2640183](https://doi.org/10.1109/TRO.2016.2640183),
14 pages, 4,871,537 bytes, SHA256
839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4.
Local original only; no redistribution license assumed. PDF p10 Fig11
actual author 100N radial force step with test fixture and source 20kHz
motor current regulation. Black commanded, red static force estimated
from winding current, blue external force sensor. **Red force trace is
not a directly measured individual winding-current trace**, whereas
Table I labels motor-driver to winding current and motor-driver to foot
force. No synchronized author raw data, calibration or controller clock
recovery. Distinct from prior 18-branch test-machine native proxy and
Fig13–15 gait force comparison.

Exact local PyMuPDF vector paths, two 199-line segments per trace,
monotone visible x coordinates; no raw path or source image exported.
Visible 0/100ms and 0/160N ticks calibrate axes. First upward threshold
crossings after 10ms, absolute 5/95,10/90,15/85,20/80N, linear interpolation
of path only (not actual samples). Independently perturb ±0.3 PDF point
x/y anchors, ±0.4N crossing level and ±0.1 point crossing time localization.
These display-sensitivity intervals are not statistical or continuous-time
force bounds. Source visible command itself has finite 10–90 rise .593ms;
not the exact actuator issue timing.

Nominal red 10–90 rise1.078ms (guard .905–1.253ms) and blue4.332ms
(4.102–4.560ms), neither overlaps printed .875ms/3.38ms. Red 15–85 and
20–80 guards overlap .875; blue 20–80 overlaps3.38. The red 5–95 first
crossing has large sensitivity because different nearby crossings can be
selected. Source does not specify threshold rule, raw timebase or red
and table current mapping; not a paper-error assertion. Table's 400Hz and
103.7Hz near .35/rise approximation; vector 10–90 would yield324.70Hz and
80.79Hz if the same formula were used, **not measured FRFs**.

Conditional unity-DC, zero-free-state underdamped second-order step
model, fitted only to external-force early maximum at25.246ms,
151.672N within 20–38ms, time relative to command display midpoint
15.128ms. This gives zeta .205675, natural50.496Hz and damped49.416Hz.
Existing OEAL RK4 1800 ×50µs checks analytic response (max difference
9.51e-8 N); 50µs is a numerical step, not recovered measurement clock.
Even this model's true conditional −3dB76.10Hz differs from its own
10–90 rise3.812ms estimate .35/tr=91.81Hz.

Held-out subsequent source trough (38–50ms) 45.244ms/52.266N and later
peak (50–65ms) 55.993ms/119.486N vs predicted next trough
35.364ms/73.301N and second peak45.482ms/113.796N. A finite 27-case
sensitivity (first peak ±2N/±1ms and command origin ±.2ms independently)
predicts trough71.194–75.327N and next peak112.255–115.461N, neither
overlaps observed ±2N allowance. Both time predictions also miss their
predeclared later windows. Thus a single-mode fit to the first visible
peak cannot explain held-out oscillation features in this fixture.
Do not assert actual modal structure, exact author response delay,
causality from display geometry, actual measured FRF, or independent
hardware/scientific acceptance. No fit to the later features.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_wensing_fig11_response --source-pdf /authorized/paper.pdf --out /fresh/result.json
OEAL_WENSING_PDF=/authorized/paper.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_wensing_fig11_response.py
```

Optional PyMuPDF only for vector source inspection. True minimal
environment runs equation/RK4 identity/negative-validation without SciPy.
