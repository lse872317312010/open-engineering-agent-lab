# Operator-local Wróbel Fig. 7 evidence panel

Renders only the reviewed conditional result archived by
`benchmarks.wrobel_figure7` (Wave28), not a new simulation. Exact source PDF
SHA256 8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997.
The operator must possess the original generated private result directory
(result.json and receipt.json); arbitrary receipts and linked files rejected.
Receipt SHA256 fa1396f3f23f1bc0f62f0aad663d5608e289d7b2f49e1bb11470ad3a414fec57.
Result SHA256 b83cbc3e9ba3e494a4c3a9a6cbdcc43e6c306954da1c44b88cfbbde329f14d8c.
Code and core identity checked before projection, and canonical JSON,
source/clock/branch/trace/count/metrics verified without simulation.
PDF/source bytes are not read at render time; the reviewed result and source
digest bind the source identity. Native behavior remains the earlier replay,
not a runtime attestation.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_wrobel_evidence \
  --root /private/wrobel-reviewed-output --out /private/fresh-evidence.html
OEAL_WROBEL_EVIDENCE_ROOT=/private/wrobel-reviewed-output PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_paper_wrobel_evidence.py
```

Eight branches / 6,440 native periods, three complete, five stopped with
a positive independent LP slack. The table distinguishes conditionally
complete and infeasible branches (no rise metric for incomplete runs).
Actual retained cycle-start dots and early-time zoom are rendered without
interpolation; metrics retain final computed endpoints. Source assumptions
and unknown Q/R/explicit MPC/fusion parameters visible, no claim of the
source's ~0.1 s rise improvement, no hardware claim. No raw original PDF or
source figures, private local paths, or external resources embedded. Keep
the generated HTML local. Optional offline fragment:
`render_local_wrobel(load_wrobel_projection(root))`. No shared renderer change.
