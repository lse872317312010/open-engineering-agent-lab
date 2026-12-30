# Hu MFPDSC private aggregate panel

Exact reviewed DOI, operator-local catalog entrypoint, benchmark SHA,
aggregate SHA and source PDF SHA are bound. The 51,605,533-byte PDF exceeds
the generic aggregate cap, so the source has an exact byte-count guard,
resolved path guard, bounded 1 MiB streaming reads and exact SHA-256.
The generic aggregate size cap remains unchanged. Loader does not decode the
PDF or recompute simulation; two exact clipped source-page RGB render hashes
(not original embedded raster hashes) bind the reviewed result.

No source image, raw waveform, source filesystem path, or source implementation
is rendered. Fig.4 speed trough and all Fig.7 24 bar display intervals,
narrative 4.7% versus display 7.8%, source-reported settling times only,
conditional endpoint/held-current/delay arithmetic, hidden-state and six
native voltage-guard rejected prefixes are explicitly separate. The source
stable measured experiment is retained; the counterexamples under assumed
flux, zero load and ideal id clamp do not establish author instability.

Use `load_hu_mfpdsc_projection(result_path,result_sha,pdf_path,catalog_row)`
and `render_local_hu_mfpdsc(projection)`. Root owns optional common renderer
and catalog wiring. Tests:

```sh
OEAL_HU_MFPDSC_RESULT=/authorized/result.json OEAL_HU_MFPDSC_PDF=/authorized/article.pdf PYTHONPATH=src:.:tests python -m unittest test_paper_hu_mfpdsc_evidence
```

Five focused standard and minimal tests include duplicate/canonical JSON,
wrong DOI/code/result, resealed output, incorrect same-size PDF and linked
source/result and balanced aggregate HTML. No shared files changed.
