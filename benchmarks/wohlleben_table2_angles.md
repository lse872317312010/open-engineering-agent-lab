# Wohlleben original Fig. 6–9 angle metric and actual-log audit

DOI 10.1002/pamm.202400027, author article VOR (CC BY-NC), exact PDF
SHA-256 4dbf68c5da43203b332cd8ed235479b260cc9a3753a55ed109e6bc894e09b7db.
Prior reviewed DaRUS DOI 10.18419/DARUS-4152 (Röder, Ebel and Eberhard,
CC BY 4.0) metadata and fourteen source data files, twelve actual
logs and two schedules. This does not rerun the authors' Neweul,
GPR, discrepancy training, or a different surrogate.

```sh
PYTHONPATH=src:. python -m benchmarks.wohlleben_table2_angles \
  --source-root "$OEAL_WOHLLEBEN_ROOT" --output angles.json
PYTHONPATH=src:. python -m benchmarks.wohlleben_table2_angles \
  --source-root "$OEAL_WOHLLEBEN_ROOT" --output angles.json --verify-only
PYTHONPATH=src:. python -m unittest discover -s tests -p test_wohlleben_table2_angles.py
```

Figs 6–9 top angle panels only (not angular velocity/acceleration).
Axis ticks are 0, 10,...s and 0/50 rad or 0/20/40 rad, visually checked
from outlined source text and geometric ticks; each panel is calibrated
independently. Three gray paths are the measured traces, red dashed
continuous and blue dashed discrete; vector connectivity and
monotone horizontal support verified. Geometric paths through dash
gaps and overlapping ink are not independent visibility or raw model
outputs. Repeated x uses the midpoint of the complete vertical span.
Predeclared 0.1s grid on full displayed 0–40s Stair0 (401 points)
or 0–59.7s Sine0 (598 points). Endpoints may be clipped within 0.002
PDF point vector rounding only. Independent 0.05/0.25 point horizontal
and vertical center-geometry sensitivities, and 0.5 point plus
half stroke-width vertical sensitivity, use extrema of each path over
the horizontal window. These are not statistical confidence intervals.
No graph, path coordinates or original logs are exported.

Table 2 eight RMSEs match mean per-repeat RMSEs on this grid within
0.000283 rad at the displayed center, not the same four-decimal
rounding in every case. Source prose .3236 vs Table2 .3237 rad for
Stair continuous same-family retained. All eight means lie within
each display envelope. Pooled RMS differs; continuous Sine/Sine
.999586 vs printed .8722 lies outside the narrow .05 point geometry
interval [.889751,1.122056], though wider intervals include it.
Per-repeat RMS, pooled and independent math.fsum parity, signed mean
endpoint, absolute mean endpoint and mean absolute endpoint all separate.
Fig8 discrete endpoint absolute mean .0863 rad vs mean absolute .3978
and printed .08; Fig9 continuous absolute mean .7191 vs mean absolute
.7515 and printed .7195. Fig9 discrete displayed endpoint 2.6753,
printed 2.5918, no error attribution. Metric definitions and preprocessing
not fully specified in original publication.

The twelve actual logs are the same source signal/load setting with
149,963 rows and 4ms median timestamp interval. Goal schedule matches
outside +/-12ms transitions, max export difference .010001mA.
Full raw support is a different window: 0.1–39.9s Stair0 (399) and
0.1–59.7s Sine0 (597) without extrapolation. Compare all six fixed
permutations of measurement curves against three candidate recorded
repeats, unwrapped absolute angle or alternate subtract-first angle;
wrong wrapped angle and empty load are negatives. Identity permutation
minimizes honey unwrapped absolute RMSE for all eight panels,
.054599–.054762 rad Stair and .025547–.025633 rad Sine. The source
curve-to-raw agreement is evidence of condition/geometry consistency,
not proof of source preprocessing, exact timestamps, or training
membership. Empty unwrapped minimum ~15.16/36.67rad and wrapped honey
~20.47/25.72rad. Model vs raw honey separate common-window comparison
also preserved (e.g. Stair continuous same-family .31986).
No author model training or source runtime clock is inferred from
vector density/spacing; article integration step is 0.1s, recorded
sample cadence is distinct. No new physical simulation, source
error adjudication or hardware acceptance.

Trusted interpreter, exact source/core and no concurrent modification
assumptions. Atomic output requires nonexisting destination; verify-only
replays and compares exact bytes on a bounded existing regular file.
