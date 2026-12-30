# Local Kim/Han single-shunt HF injection evidence

The standalone private projection reads the exact reviewed Wave73
result.json and receipt.json, with the exact benchmark entry in the
checkout. It does not read the original source PDF, call the benchmark,
or import NumPy/SciPy. The fixed receipt is a byte identity check, not
adversarial-host attestation.

```sh
python -m tools.workbench.paper_kim_single_shunt_hfi_evidence \
  --root /local/reviewed-result --out /local/new-preview.html
```

Use the actual final3/final4 reviewed result and receipt renamed to
result.json and receipt.json. The page preserves all 27 geometry conditions
and 72 native group aggregates (12 overview rows), sample epochs and
the late-first versus midpoint error counterexample. It includes no
author figure, source file path, raw current trace, or original numerical
or hardware acceptance claim.

Fragment:
`render_local_kim_single_shunt_hfi(load_kim_single_shunt_hfi_projection(root))`.
No shared renderer/catalog changes.
