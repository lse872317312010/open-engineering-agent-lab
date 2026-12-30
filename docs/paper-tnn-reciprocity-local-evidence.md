# TNN measured-data reciprocity: private derived-summary evidence

Complement of the fixed24 TNN source and the benchmark
`benchmarks/tnn_reciprocal_rates.py`. No author model checkpoint is available.
This local panel verifies a single reviewed result, evidence and ledger identity
plus the canonical code bindings and scientific scope. It does not open any
source CSV or trace CSV. It displays only aggregated RMSE, fit residuals,
relative capacities, four one-way baseline edges, source attribution and
blockers. It is not a fresh numerical replay or attestation of unseen files;
the actual benchmark receipt records those earlier independently reviewed runs.
The raw measurements and derived full trajectories are licensed CC BY-SA 4.0;
they must not be included in this panel or committed to the repository.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_tnn_reciprocity_evidence \
  --root /operator/local/reviewed-summary --out /operator/local/new-report.html
OEAL_TNN_RECIPROCITY_EVIDENCE_ROOT=/operator/local/reviewed-summary \
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_tnn_reciprocity_evidence.py -v
```

Only result.json, evidence.json and the pinned ledger JSON are required. No
trace, benchmark run, licensed data or SciPy dependency in the projection.
The HTML contains no local file paths or raw data; a caller can include the
fragment with `render_local_tnn_reciprocity(load_tnn_reciprocity_projection(root))`.
Independent full scientific, hardware and absolute SI identification gates
remain blocked. No new paper identity or authoritative catalog replacement.
