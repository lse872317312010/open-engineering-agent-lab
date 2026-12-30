# Reviewed local Ma ARR evidence panel

Optional aggregate-only view for `frontier_ma_arr` conditional experiment. It
requires the exact reviewed JSON stdout digest and exact bundled entrypoint
bytes/catalog DOI. The result pins the independent mathematical notes and
indexed-author-source URL, not source PDF bytes. No source file is requested;
no solver execution is invoked by the panel. No original waveforms, private
paths, code from the author, or fabricated traces are displayed. The panel
presents six native trace summaries, all 48 conditions and six branch metrics
(288 rows), separates true and observed synthetic-current prediction RMSE,
retains rank rejection, Eq18/Eq26 lambda range, stale voltage, unit recoding,
intercept and reversed-hold sensitivities. No original experiment acceptance.

Entry APIs: `load_ma_arr_projection(result_path, result_sha, catalog_row)` and
`render_local_ma_arr(projection)`. The shared renderer may opt into this panel
only when the exact reviewed local result is available. Catalog input policy
`bundled`; no original-author-data path is needed. Test using
`OEAL_MA_ARR_RESULT=/absolute/path/to/reviewed.json PYTHONPATH=src:.:tests python -m
unittest test_paper_ma_arr_evidence` (one shell line). Tests reject wrong catalog,
wrong digest, resealed modified content, duplicate keys and linked result paths.
