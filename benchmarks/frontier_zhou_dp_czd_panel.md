# Private numerical Zhou DP-CZD evidence projection

Use `load_zhou_dp_czd_projection(result_path, result_sha, pdf_path,
catalog_row)` followed by `render_local_zhou_dp_czd(view)`.
Exact approved canonical operator-local entry and code/source/core pins,
reviewed result digest, actual source conditions and branch/metric scope
are required. The VOR exceeds the generic panel artifact size cap but
not the generic source ingestion limit; only this exact known-length PDF
is read in bounded 1 MiB chunks. No change to generic limits. The reviewed
benchmark serializes its page identity maps with integer key sort before
JSON converts keys to strings; the loader validates those exact maps
and reproduces numeric sorting only for those two maps to check byte
identity serialization. It does not rerun the native benchmark.

Original Fig12 measured THD/h5/h7 labels are displayed separately from
conditional native tracking RMS and voltage residuals. All 30 native
cases, seven nominal/mismatch scenarios, threshold sensitivity, stale
angle, unfavorable held-issued port versus DM and nondeployable actual
voltage oracle are visible. The source unknown threshold and source
gains/actual applied voltage remain unknown. Eq5 native transform,
Eq7 Appendix sign and Eq12 q-cross arithmetic scoped checks are shown
without any full author or hardware acceptance. No source PDF, images,
raw records, paths or synthetic waveform distributed.

```sh
OEAL_ZHOU_CZD_PDF=/authorized/article.pdf \
OEAL_ZHOU_CZD_RESULT=/local/result.json \
PYTHONPATH=src:.:tests python -m unittest \
  tests.test_frontier_zhou_dp_czd tests.test_paper_zhou_dp_czd_evidence
```

Actual inputs explicitly skip when not supplied. Source-free identity,
catalog and output guards remain testable.
