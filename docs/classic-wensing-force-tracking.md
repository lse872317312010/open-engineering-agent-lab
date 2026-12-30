# Wensing original Fig13–15 Table II measured force display comparison

Exact authorized author-proof PDF SHA 839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4.
Page11 vector paths: blue proprioceptive, red externally measured, grey evaluation windows,
visually bound to Fig13/14/15 fx/fz (duty .579/.410/.298). The curves are original displayed
experimental forces, not raw synchronous acquisitions. Extract only local visible PDF
line geometry and calibrated axis ticks; each gray polygon pair defines one evaluation
window. Both traces must have a visible path at an interval, and Fz clipping gaps remain
absent rather than being bridged or filled. No pixel digitization, invented samples,
or raw data exported. Results are aggregate display integrals, not raw measurements.

Evaluate absolute and squared discrepancy by exact piecewise linear integrals. Independent
quadrature checks absolute integral; existing OEAL RK4 implements a display-derived error
accumulator with zero-crossing split, not an actual gait plant or controller. Compute
MAE/mean-absolute measured or proprioceptive, RMSE/RMS measured or proprioceptive.
Compare pooled and equal-hop average of percentages. Source Table II only states average
tracking error and shaded-window definitions, not exact denominator or raw sample policy.
None of these eight choices matches all six values even within a descriptive 0.5 percentage
point threshold. This is not proof of source error; plots can omit/clip points and
author normalization or sample weighting can differ. Do not infer whole-cycle tracking
accuracy, hardware pass or measured robot dynamics from this display comparison.
Source Fz highest duty has small visible gaps; remaining panels near full grey-window
common path coverage. The external force measurement is author's, not independent OEAL hardware.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_wensing_force_tracking \
 --source-pdf "$OEAL_WENSING_PDF" --out wensing-force-tracking.json
```
