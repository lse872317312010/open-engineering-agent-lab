# Yu/Hao RV-40E metrology: source-conditioned reversible compliance witness

Yu and Hao, Scientific Reports 12:21742 (2022), DOI
[10.1038/s41598-022-25683-4](https://doi.org/10.1038/s41598-022-25683-4).
The [publisher VOR indexed PDF](https://www.nature.com/articles/s41598-022-25683-4.pdf#page=15)
and [PMC indexed PDF](https://pmc.ncbi.nlm.nih.gov/articles/PMC9758195/pdf/#page=15)
were reviewed. Direct full-PDF binary acquisition was unavailable. No original
PDF-byte hash is asserted. The reviewed equation transcription is independently
pinned and distinct from original PDF bytes.

Source Table 1 reports three outer K1 values 15.51, 15.52, 15.50 and inner
K2 1.04, 1.06, 1.05 N·m per angular second. The PMC indexed table uses the
double-prime unit and the prose explicitly says angular second. The publisher
text parser reads a degree glyph in the same table; that is not a new source
value. Eq42/43 use reciprocals of fitted angle-vs-torque slopes for inner
±a% and the mean of the two outer intervals. No actual a value, stiffness curve,
gear ratio, tested torque endpoint or raw calibration samples supplied.

The authors describe input locked/output loaded through slowly reversed
torque, and conversion of the input reading to output-equivalent angle when
the input is not exactly fixed. Eq1–3 leave shaft/workbench torsion in the angle
difference; Eq41 compensates a calibrated error. A quasi-rigid substitute
replaces the reducer during separate MSIS/MSOS fixture calibration. The
indexed Fig11/12 graphical endpoints are approximately 500 arcsec at 50 N·m
and 450 arcsec at 2000 N·m respectively, not reducer angular deflection.
Calibration reportedly uses 0.05/2 N·m input/output intervals and three
measurements; subsequent residuals ±1/±2 arcsec refer to the calibration
setup, not absolute reducer accuracy or an independent uncertainty budget.
No finite calibration-artifact rigidity, source B-spline/RBF coefficients or
actual calibrated curve known.

The Taiwan vendor PDF URL could not be fetched; the official alternative
[English manufacturer product guide](https://www.nabtescoprecision.com/wp-content/uploads/2026/10/nabtesco_productguide_en.pdf#page=11)
lists RV-40E nominal 412 N·m rated torque, 108 N·m/arcmin reference outer
rigidity and ratio options 57/81/105/121/153. The
[official detailed catalog](https://www.nabtesco.de/fileadmin/04_Service/05_Downloads/01_Produktkataloge/RV_Katalog_EN.pdf#page=101)
distinguishes the output-load locked-input hysteresis slope from lost motion
within ±3% rated torque. Reference 108 N·m/arcmin = 1.8 N·m/arcsec.
The 8.6167 apparent ratio is not evidence the two tests share the same
specimen, sample, torque range or alpha definition. No vendor value is used as
a paper default, and K2 is not compared with the vendor outer reference.

## Actual conditional numerical witness

Static synthetic reversible two-slope torque law, assumed 412 N·m and α=3%,
10%, 20% for sensitivity. The paper's inner slope is deliberately used only to
isolate the vendor outer comparison; it is not a vendor inner slope. The two
synthetic apparatus curves share the approximate output calibration endpoint
450 arcsec / 2000 N·m, but neither is a digitized Fig12 curve. The generated
OEAL model compiles only the Eq3/41 subtraction on output-equivalent angles,
with normalized scalar arcseconds (dimensionless compiler coordinate) and a
1 s enumeration clock, not the paper's 25 kHz acquisition clock. The signed
piecewise host law is explicitly reversible, not hysteretic or a dynamic model.

Actual 54 scenarios ×82 samples = 4428 OEAL evaluations. Independent exact
rational compensation comparison has maximum 8.5265e-14 arcsec discrepancy.
Model and synthetic trace hashes are checked exactly and the canonical result
includes both identities; retained trace data are generated synthetic values,
not published author measurement traces.

No compensation leaves positive instrument torsion and biases apparent
stiffness lower. Exact synthetic compensation recovers each assumption.
If an unmodeled finite calibration artifact causes excess subtraction, the
apparent stiffness can increase. To reconcile the conditional vendor 1.8 with
paper 15.51 solely this way requires excess .491081 arcsec/(N·m), equivalent
2.03632 N·m/arcsec calibration-artifact stiffness. This algebraic witness is
not actual measured artifact rigidity or evidence that it caused the disparity.

Angle-only least-squares interval uses bounded per-sample residual
eps = 2+1/N arcsec for the assumed output-equivalent conversion, plus the
more conservative case eps=3 arcsec. The separate two-point sensitivity
adds ±2.2 N·m per torque endpoint (0.1% and 0.01% of 2000 N·m FS,
arithmetically combined instrument/DAQ specifications), not a calibrated
uncertainty budget. For α=3%, conservative two-point paper interval
12.442–20.441 versus reference 1.733–1.870 N·m/arcsec; all 36 synthetic
interval rows retain nonoverlap. Neither source is assumed wrong.
No measured stiffness uncertainty, author fitting pipeline, hysteresis,
physical plant, original numerical trajectory or hardware acceptance.

## Reproduce local derived result

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_yu_hao_rv_metrology --out yu-hao-rv.json
PYTHONPATH=src:. python -m benchmarks.frontier_yu_hao_rv_metrology --out yu-hao-rv.json --verify-only
OEAL_YU_HAO_RV_RESULT=/local/yu-hao-rv.json PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_frontier_yu_hao_rv_metrology.py -v
```

Source status for catalog: indexed_exact_text_transcription, bundled
(source-conditioned diagnostic, no PDF dependency). Canonical new entry DOI
10.1038/s41598-022-25683-4. The reviewed aggregate has SHA-256
ea42e97c8462d7ac291d162bcb5ac1c15525606e041e6dfccc8c7c248b7fcb14.
Local-only panel functions
`load_yu_hao_rv_projection(result_path, result_sha, catalog_row)` and
`render_local_yu_hao_rv(projection)` in
`tools.workbench.paper_yu_hao_rv_evidence`. They check exact catalog identity,
code, typed source-model/trace and result hashes, and specific numeric
counterexamples. Only aggregate intervals/tables displayed; no private path,
source asset or claimed actual measurement. No general registry change.
