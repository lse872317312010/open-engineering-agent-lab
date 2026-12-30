# Gao classic 6.2 paired identification supplemental local panel

Standalone private read-only APIs
`load_gao_paired_projection(result_path,result_sha,pdf_path,catalog_row)`
and `render_local_gao_paired(projection)` in
`tools.workbench.paper_gao_paired_evidence`. Use normalized absolute
operator-local paths. Exact reviewed root result SHA-256
5a43ceafdf7b0b5663496b5285ba92d235c3b58ecdf1bb2c94acaf6d22ad387a;
exact first-author PDF SHA-256
bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313.

This is a supplement to the older canonical Gao Fig.2 catalog entry,
not a replacement or claim that entrypoint executes the paired
experiment. Require canonical DOI 10.1109/iros.2017.8206141,
operator_local, classic36 / classic / id6.2, module
benchmarks.classic_gao_fig2, path benchmarks/classic_gao_fig2.py,
entrypoint SHA e395e9cf19bb7f129e5687eca1d3839eb08f5d46073754f6286b514f58986285.
Independently verify supplemental benchmark path
benchmarks/classic_gao_paired_identification.py, code SHA
1da8028fe6948f2431db83fd1aeaa80aebcf90999e60637657ab070b0e269b8e.
Reject modified/resealed aggregate, linked paths, wrong source,
wrong catalog anchor and code identity. Root owns renderer and
catalog wiring.

Panel shows actual seven traverses / 27,622 RK4 steps, all six
161-point paired group aggregates, gravity and friction RMS in
normalized permille, directional speed mismatch, differential
total load and friction asymmetry; exact source 25°C/5 kg/±100°
paired measurement conditions remain separate from synthetic rated
output/inertia/gravity and continuous velocity PI. Independent
fixed-point load inversion, DOP853 physical-state reference,
compiled Eq.16 and paired decomposition checks are exposed.
No inferred source arm geometry, raw point records, local path,
source images or invented traces; no full original numerical
or independent hardware acceptance; no model execution in panel.

Actual tests (no SciPy needed):
```sh
PYTHONPATH=src:. OEAL_GAO_PAIRED_EVIDENCE_RESULT=/path/to/root-result.json \
  OEAL_GAO_PDF=/path/to/source.pdf python -m unittest discover -s tests \
  -p test_paper_gao_paired_evidence.py -v
```
See docs/classic-gao-paired-identification.md for separate native replay.
