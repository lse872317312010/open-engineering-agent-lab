# Wang SSFM optional local aggregate projection

Bind exact reviewed source PDF (CC BY-ND 4.0), benchmark code, result SHA,
DOI and operator-local catalog policy. No original/modified source image,
raw waveform, source path, author code, or fabricated trace is included.
The loader does not decode PDF or run a solver. Source image identity in the
reviewed aggregate was independently verified by the benchmark; loader
rechecks exact source PDF bytes and reviewed code/result bytes.

The panel separates source Fig.5 display symmetry (33 markers, 16 positive
and 16 mirrored), conditional positive/signed R², literal table/units ambiguity,
selected visible intervals, numerical near-null parameter direction; source
scoped independent mathematical/filter iteration diagnostics; synthetic dq
plant held-voltage torque-port checks. Reported original gait/position and
current errors remain source context only. No full paper or hardware claim.

Use `load_wang_ssfm_projection(result_path, result_sha, pdf_path, catalog_row)`
and `render_local_wang_ssfm(projection)`. Root owns optional common renderer
and catalog wiring. Test with operator-local paths:

```sh
OEAL_WANG_SSFM_RESULT=/authorized/result.json OEAL_WANG_SSFM_PDF=/authorized/article.pdf PYTHONPATH=src:.:tests python -m unittest test_paper_wang_ssfm_evidence
```

Five focused standard and minimal tests include result hash/canonical JSON,
catalog identity, mismatched/resealed result, linked result/source, wrong PDF
and balanced aggregate rendering. No shared renderer or catalog edits.
