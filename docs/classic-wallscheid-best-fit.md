# Wallscheid 2015 author manuscript Fig5/7 red/blue and orange best-fit comparison

Exact authorized author PDF SHA 4f4ac5ba2c9c5b22d7607039f34188729837f42bd90939309a33fd998c294006.
Distinct from existing Fig6/8 histogram and direct orange deviation moment audit:
independently compare actual red measured, blue estimated temperature paths and orange
deviation paths in original Fig5 & Fig7 across all eight node panels. Printed tick
geometry provides y calibration; each left/right panel normalized x coordinate aligned
to the same displayed time span. Only common visible path support is used, vertical
zero-width strokes are not treated as time, overlapping/backtracking path y range is
retained at each uniformly spaced display column. No joining gaps, reconstruction of
raw sampled measurements, loss LUT, or temperature history exported. 4000 midpoint
columns per panel, independent 1000-column refinement, local vector color/box checks.
Source red-blue sign and direct orange corroboration are evaluated, as is reverse sign
negative comparator.

The plotted paths approximate original red measured and blue estimated temperatures;
a display column interval uses all visible path intersections, one .165 PDF point
coordinate allowance per path in addition. This is a conditional graphical tolerance,
not sensor uncertainty or guaranteed author sample error. Best-fit Eq24 displays a norm
ratio with unclear norm interpretation, compare L1 and L2 time-weighted candidates
against original printed BF, using measured temperature minus its display mean.
Conditional conservative BF boxes propagate independent path ordinate bounds through
numerator and measured-centered denominator, without asserting statistical confidence.
Direct orange L2 comparison separately shown. The source Fig5 PM red-blue mean
and direct orange mean are positive, while prior histogram diagnostic found negative
PM Fig6 mean: do not silently alter chart labels/sign or reconstruct missing original
samples. Time weighting and raw sample policy remain unknown. Fig7 SW direct orange
display mean differs from printed bias under the narrow declared graphic box; this
is not an author error conclusion. This scope is actual source display verification,
not a new LPTN model simulation or independent hardware validation.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_wallscheid_best_fit \
 --source-pdf "$OEAL_WALLSCHEID_PDF" --out wallscheid-bestfit.json
```
