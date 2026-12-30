# Classic 6.2 Gao et al. Fig7/Table III and reported operating-point checks

DOI [10.1109/IROS.2017.8206141](https://doi.org/10.1109/IROS.2017.8206141).
Exact first-author copy, source SHA256
bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313,
6 pages, 1,423,712 bytes. Source pp3031–3032 Fig7/Table III and Sec V;
Tables I/II and Eq16 native existing model. Prior Fig2 and bidirectional
identification/conditional native traverses remain separate and unchanged.
The source reports validation during variable velocity/temperature/load
operation and mentions other joints; no original sample sequence, mask,
metric definitions beyond names, or per-joint statistics are supplied.

Read six Fig7 vector rectangles with matched independent outline paths.
Both RMSE and RMSPE series normalize to velocity-only = 1. Compare against
Table III printed decimals. A 1pt total vertical uncertainty in a 98.2pt
axis bounds 0.0102 of normalized height; not a statistical confidence
interval. No figure screenshot, raw author data or waveform included.

The Table III fitness is described as adjusted R². Audit the conditional
common unweighted dataset interpretation with conventional RMSE based on
SSE/n and adjusted R² using residual degrees n-p-1. The ratio
[(1-Radj_full)/RMSE_full²]/[(1-Radj_base)/RMSE_base²] must equal
(n-4)/(n-9) given source parameter counts 3 and 8; integer n>=10,
therefore at most 6. Printed values imply about 6.20757; half-last-digit
rounding leaves the whole interval above 6. The same-data conventional
hypothesis cannot be inferred from these summaries. Alternate fit
definition, RMSE denominator, normalization, weighting, effective
parameter count or sample masks may differ; no author error is asserted.

Use the canonical existing OEAL Eq16 compiler at the precise source Sec V
condition 80°/s, 15°C, load450‰. Independent Decimal-40 exponential
reference reproduces 333.58668‰, rounded to the source 334‰. Under
steady same-output-side scale, useful load/(load+friction)=57.43%,
compatible with the source <58%. This is the source numerical model point,
not a measurement or a new synthetic trajectory; no electrical or
thermal whole-system efficiency claim. Actual rated SI torque unresolved.
Neither the source graph agreement nor this point verifies the reported
raw-data statistical performance.

    PYTHONPATH=src:. python -m benchmarks.classic_gao_metrics --source-pdf "$OEAL_GAO_PDF" --out result.json
    PYTHONPATH=src:. python -m benchmarks.classic_gao_metrics --source-pdf "$OEAL_GAO_PDF" --out result.json --verify-only

Choose a fresh output file in an existing unlinked directory; generation never
overwrites an existing result or source. Verify-only compares exact bytes without
writing.

No author raw-data, hardware or full-paper acceptance.
