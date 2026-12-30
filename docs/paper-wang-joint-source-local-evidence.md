# Wang joint ADRC: local source-measurement derived evidence

Complement of fixed24 DOI 10.3390/app15105476 and existing conditional native
joint experiment, not a replacement or new paper entry. The local fragment
pins the exact reviewed receipt, result, source and canonical entry bytes;
also checks interval aggregation, arithmetic ratios and the speed condition
conflict. The display is derived from reviewed published measurement figures
and Table 2/3 numeric cells; no original data/figure image loading or waveform
reconstruction, no author-error claim, simulation or hardware admission.

The local source-only test and its scientific limitations are documented in
`benchmarks/wang_joint_source_measurements.md`. Only result.json and receipt.json
are required. Exact published figures and raw source remain outside the panel.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_wang_joint_source_evidence \
  --root /local/reviewed-summary --out /local/new-panel.html
OEAL_WANG_JOINT_EVIDENCE_ROOT=/local/reviewed-summary \
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_wang_joint_source_evidence.py -v
```

A caller can include the fragment with
`render_local_wang_joint_source(load_wang_joint_source_projection(root))`.
This does not run the source diagnostic, read a PDF or require Pillow.
