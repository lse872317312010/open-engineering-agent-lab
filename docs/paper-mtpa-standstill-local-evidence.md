# Operator-local Motor1 standstill identification evidence

Read-only projection of the actual reviewed Wave30 result from
`benchmarks.mtpa_standstill_id`. Input local result.json and receipt.json
directory is fixed by the trusted receipt digest
ef635225983cc7d3ed20ff8c13e7a7c642d5f61f5fb9568c1ad4fb7fdbc6480d
and result digest
10a706766cde311625edf75838a2d66722d3474064e5fdfa74f2e21071548e7f.
Source PDF digest bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b,
source entry SHA dc33a3c72ad16b4b0bfffde59c07a999a64bd69c5737a46a46d3d5f7f55f3779,
and native core pins validated. Source PDF and render not reopened;
previous exact aperture digest and result immutable. Canonical receipt/result,
scope, clocks, branch and trace counts, plateau signs and independent
retained sine metrics checked without simulation. Wrong, linked, modified
or arbitrary receipts or results refused.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_mtpa_standstill_evidence \
 --root /private/mtpa-reviewed-output --out /private/fresh.html
OEAL_MTPA_EVIDENCE_ROOT=/private/mtpa-reviewed-output PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_paper_mtpa_standstill_evidence.py
```

450,000 actual Fig8 pulse and 12,000 conditional sine native intervals,
2,813 retained rows; four plots of retained sample-start dots, no
interpolation. Display Figure8 measured-ink guards, actual conditional
computed voltage/estimates, signed voltage ambiguity, Figure9 amplitude
text/caption/marked value, same-source point arithmetic, sine fitted
derivative vs actual finite-difference vs exact held-flow inverse.
Reported source output is a display guard, not digitized raw time series.
The exact-flow inverse is a self-consistency calculation with the assumed
plant parameters, not independent identification of the author's motor.
Explicit source PI/PWM/calibration/clock limitations and no source
hardware/scientific acceptance. No author raw waveform, PDF/image, local
paths, JavaScript or external resource in generated HTML. Keep it private.
Optional fragment `render_local_mtpa_standstill(load_mtpa_standstill_projection(root))`.
No shared renderer change.
