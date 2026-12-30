# Archived P3 current-loop navigation

The existing current-loop workbench card now links to its two actual fixed B1
experiments, not a new study or new model. The full original records are in
`evidence/toolkit/current-loop-design/2026-12-10/p3/ledger/`. The pass and fail
ledger IDs, experiment/result identities, verification and repeat records, byte
inventory, source and current graph/template pins are in
`tools/workbench/p3_native_view.py`.

Both cases contain 401 original 13-column samples, 400 control intervals and
a terminal plant state with carried previous voltage/reference/flag; 50 µs
control / 5 µs integration, delay 0; 48 V, 5 A q-axis step at 1 ms, 10 A current
limit, bandwidth/tracking 50 or 2000 s⁻¹. Archived fail (steady error ≈2.0277 A,
unsettled) and pass (≈0.0001291 A, settling 0.0019000000000000002 s) are retained.
Current metric compatibility gives 0.0019 s for the pass, separately disclosed,
not a replacement or new gate. Duty/angle epoch and row/terminal consistency
are checked without replaying the plant.

The original result embeds the historical source commit
`6709e916ba91ad9fc2a3cecf027d9e4dd398584d`. Nine source blobs were obtained at
that exact commit through the authorized repository connection and checked
by Git blob SHA-1 and SHA-256. Current control PI, PMSM, transforms, IR and
experiment executor are byte-identical. FOC (fractional delay extension),
metrics (tick-stable settling), FOC I/O and agent tools have changed. The
current zero-delay compatibility view uses the existing native graph and
template, not a claim of exact historical changed-source-line equivalence.
No original code copies are embedded. No hidden PI accumulator, feedforward
or issued voltage is reconstructed as recorded. There are no position/speed
outer loops, ADC/Clarke feedback path, PWM switch waveforms or hardware
measurements in this archived model.

The standalone output retains both cross-linked native pages, original
ledger and verification JSON, CSV serialized from their original rows and
their view JSON. Example:

```sh
PYTHONPATH=src:. python -m tools.workbench.p3_native_view \
  --case pass-2000 --ledger 74a2db367c5759969023a3e7b9edb5e1c84fe353b8f2df148424e84474f8857d \
  --output /private/fresh-p3-view
```

The existing workbench catalog build does the same for the current-loop card;
other cards, default paper workbench and source report template are unchanged.
No remote asset, new physical build, release, solver, or new directory row is
needed. Both exact case identities are checked before creating new output.
