# Long regeneration loss local evidence panel

Optional operator-local projection (not new model or hardware acceptance). Pass
the exact reviewed aggregate result SHA, local source directory, and verified
catalog row to `load_long_regen_projection`, then render using
`render_local_long_regen`. No common renderer edits are required by this module.

The loader checks the catalog's DOI, policy, cohort, entrypoint bytes, canonical
reviewed JSON, 13 exact source files and selected aggregate relationships before
display. It performs only byte and pure-Python aggregate checks; no SciPy
optimizer, source script, raw CSV decode or native replay. The panel distinguishes
manufacturer transcription, original author bench data, model-based fit and
stationary equation checks. No raw arrays or source paths are displayed. Author
P0 calibration is not held-out validation; the independent lifted-wheel run is an
author-data holdout, not independently acquired hardware data. All structural
rank, alternative loss fit and domain failures remain visible.

Focused actual test invocation (with operator-local authorized artifacts):

```sh
OEAL_LONG_REGEN_EVIDENCE_SOURCE=/absolute/source \
OEAL_LONG_REGEN_EVIDENCE_RESULT=/absolute/result.json \
PYTHONPATH=src:.:tests python -m unittest discover -s tests -p test_paper_long_regen_evidence.py
```
