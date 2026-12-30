# Zwerger source HIL display local derived evidence

Complement of fixed24 DOI 10.1016/j.isatra.2024.12.037, preserving prior EKF
model evidence and the original catalog identity. This is an exact reviewed
source-derived result and receipt; not a HIL run or raw data attestation.
It verifies receipt, source, canonical code/core and source arithmetic
identities and recomputes visible interval gaps, conditional Eq7 corner
arithmetic and displayed operation-count formula sums. Primary/wider interval
bars are the reviewed visible aggregate bounds, not reconstructed source plots.
The source Figure9/10/11/12/13 images and raw data are not loaded or included.
Wider guard removes the final Ld separation; source unknown timing,
occlusion, parameter and execution-cost conventions remain.

See `benchmarks/zwerger_hil_source_plateaus.md` for actual source review,
method and limitations. No author-error accusation or independent hardware
validation. Only result.json and receipt.json are needed.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_zwerger_hil_source_evidence \
  --root /local/reviewed-summary --out /local/new-report.html
OEAL_ZWERGER_HIL_EVIDENCE_ROOT=/local/reviewed-summary \
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_zwerger_hil_source_evidence.py -v
```

Fragment: `render_local_zwerger_hil_source(load_zwerger_hil_source_projection(root))`.
