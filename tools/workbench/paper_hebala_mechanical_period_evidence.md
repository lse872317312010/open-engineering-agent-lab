# Private Hebala mechanical-period evidence panel

Operator-local exact Wave49 derived receipt/result only, with source SHA and
canonical benchmark bytes pinned. No source image, PDF, original dataset or
simulation re-run. Displays finite registered image bounds and conditional
triangle-inequality necessary limit for any fixed electrical-period map in
M15; preserves Table17/18 as separately author-reported values. Never implies
raw FEM verification or hardware/model acceptance, and does not constrain a
mechanical-angle-aware map. No author-error claim.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_hebala_mechanical_period_evidence \
  --root /authorized/local/reviewed-run --out new-local.html
OEAL_HEBALA_PERIOD_EVIDENCE_ROOT=/authorized/local/reviewed-run \
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_hebala_mechanical_period_evidence.py
```

`render_local_hebala_mechanical_period(load_hebala_mechanical_period_projection(root))`
returns the fragment for the existing private workbench. Source data concept
DOI is preserved, but version 3 raw bytes have not been obtained. Do not publish
raw images or infer the exact source per-sample waveforms from this panel.
