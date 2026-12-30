# Zhang Hall private aggregate evidence projection

Standalone optional panel, exact reviewed aggregate SHA, exact local University
of Bath accepted manuscript PDF SHA and exact catalog/benchmark code identity.
The reader checks source file hash before use and does not require optional
PyMuPDF or rerun the computations. A fresh repository cover may differ; do not
silently replace pinned source with a new download. No paper image, waveform,
original data file, or path is displayed. The original Fig23 12 marker
coordinates and conservative aperture bounds are separate from six synthetic
native transform conditions and eight short-window rank/condition cases; source
calibration coefficient/condition, original response and low-speed limitations
are context. Not original data/hardware/closed-loop replication.

API `load_zhang_hall_projection(result_path, result_sha, pdf_path, catalog_row)`
and `render_local_zhang_hall(projection)`. Catalog `operator_local`.
Verify via `PYTHONPATH=src:.:tests OEAL_ZHANG_HALL_PDF=/absolute/source.pdf
OEAL_ZHANG_HALL_RESULT=/absolute/result.json python -m unittest
 test_paper_zhang_hall_evidence` on one shell line. Full and minimal runtimes
run the same tests; no optional PDF decoder needed for projection. Negative
checks: linked and wrong PDF, resealed modified output, wrong catalog/code
and result identity, JSON duplicate keys. Root owns integration.
