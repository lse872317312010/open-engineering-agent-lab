# Hu FSCD Fig13 private source interval/native comparison

Read-only complement to the existing fixed24 DOI 10.1109/TTE.2025.3619989
row and prior first-step label audits. The exact reviewed result and receipt,
entry and canonical model/core are pinned. The panel verifies source interval
aggregation, uncertainty counts, native sample identity/clock, containment
and failed source distances. It uses the acknowledged published-figure
display intervals from the reviewed result; no source PDF or image, raw
sample reconstruction, or fresh benchmark execution. Per-epoch SVGs are
bounds and genuine retained native samples, not a reconstructed author curve.

Previously reviewed experiment in `benchmarks/hu_fig13_source_holdout.md`.
Institutional accepted paper personal use only. All raw source and source
images remain operator-local; only result/receipt needed here. No hardware or
full paper admission, or author-error accusation. It preserves all missed wide
intervals and the unresolved/annotation-ambiguous cases.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_hu_fig13_evidence \
 --root /local/reviewed-result --out /local/new-report.html
OEAL_HU_FIG13_EVIDENCE_ROOT=/local/reviewed-result \
 PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_hu_fig13_evidence.py -v
```

Fragment integration: `render_local_hu_fig13(load_hu_fig13_projection(root))`.
