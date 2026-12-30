# Optional private Yu LNS/DPCC evidence panel

Call `load_yu_lns_dpcc_projection(result_path, result_sha, pdf_path,
catalog_row)`, then `render_local_yu_lns_dpcc(view)`.
Only reviewed operator-local aggregate, source identity and exact canonical
catalog entrypoint are accepted. The benchmark and compiler/source/native
core pins are checked, as are SHA-256, canonical JSON, values and scopes.
The 29,005,427-byte exact VOR is hashed via 1 MiB chunks; this does not
change the generic source importer 20 MiB limit or mark generic ingestion
as passed. No original PDF, image, raw data, path, waveform, or source plot
is rendered. Table 2 experiment THD and Table 3 percentage points
are distinct from independently calculated relative reduction, and
distinct from the conditional native tracking-error metrics. All 30
native cases, source gain integers, switching discontinuities, epoch and
flux arithmetic, sufficient-theorem hypothesis checks and adverse cases
are retained. No source THD simulation or full closed-loop/hardware claim.
No benchmark execution in the loader.

```sh
OEAL_YU_LNS_PDF=/authorized/article.pdf \
OEAL_YU_LNS_RESULT=/local/result.json \
PYTHONPATH=src:.:tests python -m unittest \
  tests.test_frontier_yu_lns_dpcc tests.test_paper_yu_lns_dpcc_evidence
```
Without the local inputs, actual projection tests skip explicitly. Identity,
catalog, publication guard and source-free numerical tests remain.
