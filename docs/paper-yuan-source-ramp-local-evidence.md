# Yuan source speed-ramp local evidence

Private read-only complement of original fixed24 DOI 10.1109/TIE.2025.3567673.
This is a single previously reviewed receipt and result, not a complete
verification of unseen files, source acquisition or replay. Canonical entry,
native implementation/core and source identities are pinned, and source
aperture arithmetic, sparse native clock, failed amplitude comparisons and
TableII units are retained. No original PDF or source plots are read or
recreated. Native plots contain only the 195 recorded endpoint samples in
each branch; do not treat them as full-resolution trajectories or measured
hardware. Full-period peaks were previously calculated by the benchmark.
No original/hardware acceptance or author-error claim.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_yuan_source_ramp_evidence \
  --root /local/reviewed-summary --out /local/new-panel.html
OEAL_YUAN_SOURCE_RAMP_EVIDENCE_ROOT=/local/reviewed-summary \
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_yuan_source_ramp_evidence.py -v
```

Only result.json and receipt.json required from the reviewed output, plus the
exact repository modules. The source experiment remains in
`benchmarks/yuan_source_speed_ramp.md`. A caller can include the fragment
using `render_local_yuan_source_ramp(load_yuan_source_ramp_projection(root))`.
