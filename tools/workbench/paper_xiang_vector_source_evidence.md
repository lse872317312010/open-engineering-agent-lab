# Private Xiang source-vector evidence panel

Exact reviewed Wave68 derived result/receipt, source extraction/transcription
and benchmark bytes. Renders aggregate only, with no need for PyMuPDF, source
PDF, vector paths, raw hardware data or model re-run. Includes displayed
harmonic DFT vs bar labels, absolute vs normalized reduction, broad
post-compensation uncertainty, visible half-nominal time and terminal envelopes,
top-clipped groups and separate conditional nonclipped maxima. No source
raw paths or point data output. No author-error inference or full model/hardware
claim. Different from earlier Fig13/14 calibration panel.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_xiang_vector_source_evidence \
 --root /authorized/local/reviewed-run --out new-local.html
OEAL_XIANG_VECTOR_EVIDENCE_ROOT=/authorized/local/reviewed-run PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_paper_xiang_vector_source_evidence.py
```

Use `render_local_xiang_vector_source(load_xiang_vector_source_projection(root))`
for the existing private workbench. Exact receipt or source/entry mismatch fails
closed. Actual drawn vertices are not author acquisition samples, threshold
crossings are display semantics rather than controller timing.
