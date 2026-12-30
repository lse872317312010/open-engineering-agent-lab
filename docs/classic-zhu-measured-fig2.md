# Zhu/Howe original Fig2 measured source-display cross-check

Exact original authorized source SHA 0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db.
Distinct from Fig9 pole arc and Fig10/11 skew. Original Fig2 p408 shows analytical,
finite-element and measured cogging torque. Source text describes bore/rotor/hub radii
73.27/71.97/62.87 mm, axial length95mm, openings3.8mm, bonded NdFeB remanence.56T.
Specific Fig2 slot/pole number is not supplied here; 10° displayed period provides a
conditional Nc=36. No claim to identify unique geometry or original field solution.

Original page3 render at 300dpi, 2550×3300. Reviewed crop x300:1190/y255:915;
visible x43→855 corresponds 0→10°, y41→622 corresponds +6→−6 Nm.
Four manually associated solid analytical trace points are calibration anchors, five
different solid points held (including opposite half-cycle), eleven visibly distinct
measured black circles and FE hollow squares matched by horizontal position. Overlapping
markers excluded from selected evidence, not filled; local ink presence guarded but
not automated trace-identity proof. Coordinates are approximate display readbacks,
with conservative ±.12Nm analytical and ±.25Nm marker boxes, ±.03° assumed angle
uncertainty in predictions. These are not measurement errors. Figure source values
can differ from raw traces and sampling details remain unknown.

Fit three finite sine coefficients *only* to four analytical points with fixed 10°
period, no phase fit. Existing compiled OEAL Eq1 with scale inputs evaluates all
31 selected points; independent least-squares and direct matrix features verify the
candidate. Exact propagation of fixed-x training ordinate boxes through pseudoinverse,
plus conservative derivative bound for held angle uncertainty; training x uncertainty
not reoptimized, so conditional prediction boxes, not full statistical uncertainty.
Measured and FE traces never calibrate coefficients. Report source marker pair
interval overlap independently; no whole-waveform accuracy or new physical hardware
validation. Source measured display itself is not an independent hardware run by OEAL.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_zhu_measured_fig2 \
 --source-pdf "$OEAL_ZHU_PDF" --out zhu-measured-fig2.json
```
