# Zhu 2020 private source and conditional prediction evidence

Operator-local reviewed aggregate result and receipt as `result.json` and
`receipt.json`; loader checks exact source/PDF-page identities from the sealed
result, exact result/receipt bytes, entry code and six core dependency hashes.
Does not access source PDF/page images, rerun experiments or use the network.

    python -m tools.workbench.paper_zhu_deadbeat_prediction_evidence --root /local/evidence --out /local/new.html

Private workbench fragment API:
`render_local_zhu_deadbeat_prediction(load_zhu_deadbeat_prediction_projection(local_root))`
from `tools.workbench.paper_zhu_deadbeat_prediction_evidence`.

Numerical-only: 10 actual source display extents with ±3 and ±6px guards,
caption condition conflict, strict source extraction refusal, typed Eq22/23
and Eq25/28 flux dimension/sign discrepancy, Eq34/36 scalar Jury results.
18 conditional native branches, sample vs modeled boundary RMS separately,
all out-of-rating samples and clamps preserved. No source image or original
trace reconstruction, no author sensorless Luenberger/PLL, full hardware or
scientific acceptance. Pure Python standard library; source identity or
changed code fails closed.
