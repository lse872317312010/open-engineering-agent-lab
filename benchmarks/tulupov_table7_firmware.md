# Tulupov Table 7 and Fig. 15 publication-scoped comparison

Exact author preprint v1.0 DOI 10.5281/zenodo.22767461 and CC BY 4.0
software/data v2.0.0 DOI 10.5281/zenodo.21826940, immutable package commit
59e53edd4c3102828595c097e12d7b1a581f3346. Reuse exact PDF/package and old
source/native pins from the reviewed cross-machine runner. Author scripts
and notebook read only as specification, never executed. No raw data export.
Trusted interpreter, isolated checkout and nonconcurrent source/output.

Table 7, §8: 372 training points at 976.5 rpm only; 396 cross-speed at
2929.5 rpm and 15 random points, all survive the source rectangular
domain. This is offline evaluation: the stricter OEAL physical hull is
not relaxed. Five models independently fit/evaluate as in static source
code, no holdout fit or tuning. Constant dq is a two-coefficient linear
model. Polynomial 2/3 use population-centered/scaled d/q coordinates
and monomials; QR agrees with separate SVD. COTM uses the reviewed
five-coefficient OEAL implementation. LUT has 22×18 nodes, 372 measured,
24 reconstructed: Delaunay linear 4, nearest 20, no nearest distance ties;
explicit bilinear versus regular grid and independent simplex-coordinate
reconstruction agree within 1.43e-14 Nm. Calibration LUT zero RMSE is
interpolation, not independent fit accuracy. Printed memory is float32
values-only, excludes 40 axis elements and four polynomial standardizer
mean/scale elements unless algebraically folded into the raw coefficients;
not total firmware memory. No new firmware timing run.

34/35 printed fields compatible with symmetric half-last-place intervals:
constant dq cross-speed RMSE 14.334998036410196 vs printed 14.34,
lower 14.335; negative deficit 1.96359e-6 Nm (QR/SVD parity ~2e-13);
retain as a mismatch, not author error. Other original metrics match.
No arbitrary tolerance expansion. Closed intervals do not establish
the author's exact tie-rounding rule.

Fig.15 §9.2: 22+22 original processed firmware records with 22 distinct
identical commanded torque points, no missing points. The published
R²/RMSE/MAE are computed separately on each measured series against
its same common torque references, not from the offline fitted
predictions. New .9999000646/.649486805/.546781176, old
.9804094217/9.093568092/6.178327049, 6/6 printed fields compatible.
Source measurement-derived comparison, no new hardware, no physical
controller replay, no causal attribution of the firmware difference.
Table 7 and Fig.15 verdicts deliberately separate; original full-paper
acceptance unchanged. No earlier Table5/6/8 replay.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.tulupov_table7_firmware \
  /private/exact-source --output /private/fresh-result.json
# repeat with --verify-only for byte parity in same environment
```

SciPy optional for actual source LUT comparison; minimal source-free
tests require NumPy. Exact archive not included.
