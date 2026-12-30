# Gao 2017 Fig. 2 held plot-branch diagnostic (classic 6.2)

This complements the independently reviewed Fig. 3(b), Fig. 5(a/b) and
Table III evidence; those results are not repeated. It uses only the
authorized exact first-author PDF with SHA-256
`bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313`.
Original page 3029 (PDF page 3), Fig. 2, source Eq. 8 printed parameters
58.47, 288.28, 90.17. Do not redistribute the PDF, original raster or
digitized plotted data. Only aggregate engineering metrics are emitted.

Run with Python NumPy, SciPy, Pillow and Poppler pdftoppm, using a fresh
output JSON:

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_gao_fig2 --source-pdf "$OEAL_GAO_PDF" --out fig2-result.json
OEAL_GAO_PDF=/authorized/exact.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_gao_fig2.py -v
```

Coordinates calibrated against the −100/+100 deg/s and −250/+250 permille
grid ticks (x 1529.5/2366.5 and y 871.5/279) at 320dpi. Threshold
blue pixels, group horizontal support, omit merged groups wider
than a single marker. Five groups (2 positive and 3 negative) omitted.
Sixteen positive plotted mark centers fit Eq.8 (three parameters) and
a negative-control Coulomb/linear-viscous model (two parameters) by
least squares in permille. Fifteen isolated negative marks serve as a
held **plot branch**, not independently acquired experiments. Symmetry
construction or experimental pairing is unknown. Magnitudes are used
only after recording direction. No extrapolation across zero, no SI
rated torque inferred.

Held branch center RMSPE: printed Eq.8 1.7721%, positive-only nonlinear
2.8723%, positive-only linear 5.1639%. ±4px mark-center allowance
plus ±1px axis-end calibration (5.1px combined) gives conservative
held-score intervals [0,5.9830]%, [0.1479,7.0461]%, [2.8388,8.6305]%.
Fixed fitted coefficients are used for these intervals, not uncertainty
in the training fit; actual sensor accuracy and covariance unknown.
Intervals overlap, so a superiority claim is not warranted. The source
reported RMSPE <2.319% for its own all-data fit; ours is not that metric.
No source error, dynamic stick-slip, actual controller, original complete
scientific reproduction, or hardware acceptance is established.

The [paired gravity/friction identification](classic-gao-paired-identification.md)
complement uses source Eq10–12, same-angle bidirectional data and independent
causal mechanical checks. It does not replace this original Fig.2 audit.
