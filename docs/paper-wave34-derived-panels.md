# Wave34 local derived-only panels

Colgate's canonical classic 8.7 catalog entry remains its original Figure 4
Z-width audit. The separate passive-surrogate study is shown as a supplemental
panel, not a replacement source or full-paper acceptance. Its aggregate must
be the root-verified JSON with SHA-256
`cd5b414741bbdce42be672e5d7349a1d2ba729f0bde7efee65ef838097ab7fcb`.
Reproduce it using the exact authorized local PDF, not a network download:

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_colgate_unilateral \
  --source-pdf "$OEAL_COLGATE_PDF" --out colgate-unilateral.json
```

Bassani is a distinct canonical frontier DOI 10.3390/electronics13173442.
Its root-verified result has SHA-256
`7434d033cd842237209b896cd2b2ea7bf3ab156f746a0ff32a49c7968abd9fb8`.
Produce this JSON with the exact authorized local PDF and processed workbook:

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_bassani_avc "$OEAL_BASSANI_SOURCE" > bassani.json
```

The panels use only those aggregate JSONs, plus current reviewed checkout
code/fixture identities and the corresponding read-only catalog row. They do
not open the original PDF, workbook, archive, or WAV files, do not copy
private file paths into HTML, and do not regenerate simulations or claim
hardware verification. Exact byte hashes bind a reviewed local aggregate;
they are not authenticated authorship or a new independent measurement.

The independent adapter functions are
`load_colgate_unilateral_projection(path, sha256, catalog_row)`,
`render_local_colgate_unilateral(projection)`,
`load_bassani_avc_projection(path, sha256, catalog_row)`, and
`render_local_bassani_avc(projection)` in their named modules beneath
`tools/workbench`. The caller uses the existing workbench's local-only
panel attachment under the matching DOI; no new global command router
or physical dependencies are needed.

```sh
OEAL_WAVE34_COLGATE_RESULT=/private/colgate-unilateral.json \
OEAL_WAVE34_BASSANI_RESULT=/private/bassani.json PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_paper_wave34_derived.py -v
```

The existing workbench exposes these through `--local-colgate-unilateral JSON SHA256`
and `--local-bassani-avc JSON SHA256`. The Colgate CLI also supports
`--verify-only` for the existing aggregate.
