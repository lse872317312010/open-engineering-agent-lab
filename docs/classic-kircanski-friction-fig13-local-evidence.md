# Local reviewed Kircanski classic7.4 Fig13 numeric evidence panel

Additive to actual contact, stiffness/hysteresis, FRF and free-motion
evidence. The canonical Fig14 catalog row and historical classic7.4
row, exact original PDF, core, code and aggregate are pinned.
Reviewed aggregate SHA-256
`9c535365cf13a7784a97990d31232fe7a98796f264afbc4880265bcf964141b5`.

```sh
PYTHONPATH=src:. \
OEAL_KIRCANSKI_FIG13_RESULT=/absolute/reviewed-aggregate.json \
OEAL_KIRCANSKI_FIG13_PDF=/absolute/source.pdf \
OEAL_KIRCANSKI_CONTACT_RESULT=/absolute/prior-contact.json \
OEAL_KIRCANSKI_STIFFNESS_RESULT=/absolute/prior-stiffness.json \
python -m unittest discover -s tests -p test_paper_kircanski_friction_fig13_evidence.py
```

Read-only rendering requires local exact source and aggregate; contact
and stiffness optional for prior-panel tests. No rasterization or
original source image, raw data or private paths in the projection.
Shows source axis conflict, 32 signed displayed residual intervals,
reflection coordinate negatives, same-graph non-independent
corroboration, missing time/direction/speed and prescribed native work
results including the factor-50 error when mixing output-side torque
with motor-side angle. Actual fixed output work is zero, not the
equivalent reflected work. No source motion or hardware claim.
