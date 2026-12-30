# Wohlleben private aggregate projection

Use `load_wohlleben_fourbar_projection(result_path, result_sha, source_root, catalog_row)`
and `render_local_wohlleben_fourbar(projection)` with the exact reviewed result
digest, bound frontier entrypoint, operator-local publisher VOR and all source
asset identities. The projection does not re-run the benchmark, decode data
or expose raw file paths. It renders source port/clock discrepancies, including
the 19 present-current unsigned anomalies supported by the official register
manual, and all 36 grouped model/port/family rows across 3 horizons (108 tests).
Original author Neweul/GPR model, author split, full closed loop and independent
hardware not established. Goal current can outperform signed measured-current
surrogate; raw uncorrected current is a nonphysical negative control only.

```sh
OEAL_WOHLLEBEN_ROOT=/absolute/source \
OEAL_WOHLLEBEN_RESULT=/absolute/result.json \
PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_wohlleben_fourbar_evidence.py
```
