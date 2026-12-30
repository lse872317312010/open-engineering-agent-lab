# Le Tien (2008), original Fig. 12 point-to-point tracking error audit

DOI 10.1109/IROS.2008.4651049, DLR institutional archived conference
paper (https://elib.dlr.de/55742/), PDF SHA-256
`1e30d6505df0dcaf8c68d7fefc80a8f96ff0a5275c1636b6f4a429b9a044646f`.
Supply the exact authorized local PDF, not a related paper or a source screenshot.
PyMuPDF is optional and imported only after source identity validation.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_letien_fig12 \
  --source-pdf "$OEAL_LETIEN_PDF" --out letien-fig12.json
PYTHONPATH=src:. python -m benchmarks.classic_letien_fig12 \
  --source-pdf "$OEAL_LETIEN_PDF" --out letien-fig12.json --verify-only
OEAL_LETIEN_PDF="$OEAL_LETIEN_PDF" PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_letien_fig12.py
```

This extends the existing classic 6.4 source-bound native observer and Fig.
7–9 plateau evidence, without rerunning synthetic simulations. It audits
the actual last-page vector paths of Fig. 12, for the point-to-point
trajectory. Blue is no compensation, red is friction observer. Degree
units are interpreted from Sec. VI. Both axes use printed tick strokes.
The 521-point grid spans 2.2–7.4 s; this is a display grid, not the
original sample period. All visible path intersections are retained.
Curve approximations at 16/64 cubic subdivisions are compared. Per-point
vertical interval includes 0.5 PDF point and an additional 10% scale
sensitivity; it is a conditional display uncertainty, not a confidence
interval. Missing plotted support is rejected rather than imputed.
The 6.5–7.4 s late display window is not an inferred stationary
segment or synchronized measured sequence.

All seven sampled observer RMS intervals lie below their respective
uncompensated intervals. For joints 2 and 3 the observer late-window
signed error intervals are still negative, consistent with the source
discussion of nonzero steady error. This comparison is across different
experiment runs, not a paired sample-wise test. No original controller
gains, measured torque time streams, sensor scale, sample clock or
failed model-only endpoint limit-cycle record is present. The source
also does not establish an Eq. 18 correction or full passivity from
these display paths. No seven-axis native model, hardware or full
scientific acceptance is asserted.
