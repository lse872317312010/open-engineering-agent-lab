# Hebala 2026: mixed-eccentricity period admission from displayed residuals

Exact CC BY 4.0 original PDF, DOI 10.3390/data11120327, 31 pages. Figure 13
on page 26 contains the M15 four-electric-period FEM result minus the
four-fold repeated original single-period reference. 4 pole pairs; one
mechanical revolution comprises four electrical periods. Source FEM archive
concept DOI 10.5281/zenodo.23839442; article specifies version 3, but exact
archive bytes/version record not obtained (Zenodo 429, DataCite 503).

Do not claim author raw FEM, full simulator validation, OEAL native plant
confirmation, or hardware. The original source image itself is not output.

Independent necessary lower bound: for any fixed 90-degree mechanical-period
map differing from the repeated reference by c(phase), the approximation must
use the same correction at corresponding phases. If first-cycle displayed
residual is bounded by absolute A and the later displayed residual is at least
B, then any common c has max absolute error at least max(0,(B-A)/2), by the
triangle inequality. The midpoint is a feasibility witness at equality for
the closest possible pair. It is not an optimal map fit or controller limit.

We pin the original PDF and exact embedded Fig13 RGB pixels. Orange residual
ink is selected at three thresholds; 15/30px vertical guard. Horizontal phase
is guarded under both global and piecewise tick calibrations plus 20px. Select
an interior peak in the third period whose entire phase interval lies in the
first-period 10..70 degree phase interval. Verify continuous visible x coverage
in first-period aperture. The observed bounds are conditional on figure
registration, line visibility, and interpretation of the source repeated
reference; they are not statistical confidence limits or raw FEM sample data.
Table 18 group maxima are retained for context only, not independent replay.

```sh
PYTHONPATH=src:. python -m benchmarks.hebala_mechanical_period_guard \
 --source-pdf /authorized/source.pdf --out new-private-run
OEAL_HEBALA_SOURCE_PDF=/authorized/source.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_hebala_mechanical_period_guard.py
```

A future map adapter must retain mechanical-angle phase for this mixed condition;
a simple electrical-angle seam closure can fail even with small mean torque error.
No source raw data is distributed and no auto application of the source result.
