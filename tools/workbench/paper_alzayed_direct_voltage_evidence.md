# Private Alzayed direct-voltage MTPA evidence

The standalone private panel reads only the exact reviewed Wave81
result.json and receipt.json, and checks the pinned benchmark code file.
It does not read PDF/render files, import NumPy/SciPy/Pillow, or execute
source equations and simulation. Pins establish byte identity rather
than an adversarial-host attestation.

```sh
python -m tools.workbench.paper_alzayed_direct_voltage_evidence \
  --root /local/reviewed-result --out /local/new-preview.html
```

Use exact final3/final4 reviewed artifacts renamed result.json and
receipt.json. Contains original Eq4/5/7 numeric limitations, conditional
source Fig5/6 torque-current bounds, four visible peak-reduction
comparisons, source Table2 IAE normalization, all16 actual electrical
branches including five explicit current-guard exits, and two selected
completed10rpm cases with 100 retained model samples per axis/case.
No fabricated source trace, author images, raw original waveforms or
full speed-loop/independent hardware acceptance.

Fragment:
`render_local_alzayed_direct_voltage(load_alzayed_direct_voltage_projection(root))`.
No shared renderer or catalog edits.
