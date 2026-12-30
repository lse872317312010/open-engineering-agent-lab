# Private numerical Zezula Fig5 transient source display evidence

Use `load_zezula_fig5_transients_projection(result_path, result_sha,
pdf_path, catalog_row)` followed by `render_local_zezula_fig5_transients(view)`.
This is the same existing Zezula 2025 DOI and canonical steady-data
entrypoint, not a new catalog identity. Exact old entrypoint bytes,
new display code, result digest, and author preprint identity all
verified. The exact 4,640,883-byte local PDF exceeds the ordinary
projection artifact cap; dedicated bounded 1 MiB hash only, no
generic limit change. Loader works without optional PyMuPDF.

Source velocity-transient ZIP member HTTP 429 remains unacquired, no
alternate endpoint. Actual Fig.5 load/velocity display geometry is a
distinct scope, not the earlier steady MAT source. All 8 panel paths,
32 overlapping intervals, missing support and both engineering stroke
bounds are shown. Processed torque is not direct raw sensor voltage or
torque, no actual speed/voltage signal or ADC epoch inferred. Wider
overlap is retained and no hardware/ATO causal inference is made.
No raw paths, source images or waveform points; no new paper or
closed-loop/hardware acceptance.

```sh
OEAL_ZEZULA_FIG5_PDF=/authorized/author-preprint.pdf \
OEAL_ZEZULA_FIG5_RESULT=/local/result.json \
PYTHONPATH=src:.:tests python -m unittest \
  tests.test_zezula_fig5_transients tests.test_paper_zezula_fig5_transients_evidence
```

Source-vector replay explicitly skips if the optional decoder is absent.
Actual aggregate projection and source identity still tested in minimal.
Output guards are tested separately.
