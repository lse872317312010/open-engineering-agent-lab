# Local reviewed Jansen classic5.5 Fig13 numerical panel

Additive private evidence; canonical Fig10 catalog row, historical
classic5.5 row, exact original PDF, Fig10 legacy code, supplement
and native core, and reviewed result are pinned. Aggregate SHA-256
`67519e380607ea8a88a43d563472ed0b7ed0d87f3fcfc71419c3eefcb8aa4dba`.

```sh
PYTHONPATH=src:. \
OEAL_JANSEN_FIG13_RESULT=/absolute/reviewed-aggregate.json \
OEAL_JANSEN_FIG13_PDF=/absolute/source.pdf \
OEAL_JANSEN_FIG8_RESULT=/absolute/prior-loading.json \
OEAL_JANSEN_PWM_RESULT=/absolute/prior-clock.json \
python -m unittest discover -s tests -p test_paper_jansen_fig13_kinematics_evidence.py
```

Actual source and aggregate required for read-only rendering; older
Fig8/Fig12 aggregates optional for regression test. Standard/minimum
environments support panel without source rasterization. All 16
held displays, one measured training window, all five conversion
hypotheses and near-zero miss are visible. Display angle/velocity
normalization and time registration remain uncertain; no source
error or original observer/hardware claim. No graph image,
reconstructed waveform or private path is published.
