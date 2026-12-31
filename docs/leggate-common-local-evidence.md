# Leggate private common-support comparison

An optional read-only aggregate view for the existing classic 1.3 identity
(10.1109/41.564157). It verifies exact canonical historical, catalog and raw
manifest rows, pinned runner/dependencies, and exact reviewed aggregate bytes.
The original catalog and source/artifact status remain untouched. The route
requires historical inventory so evidence attaches to the original row.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_experiments \
  --catalog /local/catalog.json --output /local/new.html --include-historical \
  --local-leggate-common /private/aggregate.json \
  0abd2adf8a89c9fde2651897c1d54d4dcf920324e55945e9b45d4abf887f8454
```

The panel presents all eight common-support counts and all 48 branch
aggregates. Empty supports are null: at 10 kHz/.57/.17, both TCR branches
admit 1,282 individual phase pulses but zero complete three-phase carriers.
No raw waveform or pulse timestamps are rendered. Signed complex alpha-beta
projection magnitudes and conditional weak full-period error bounds are
shown, not author harmonic suppression, THD or reconstructed missing voltage.
It reads no source PDF (exact bytes unavailable), invokes no experiment, and
never claims author performance, true hardware, source acquisition or full
scientific acceptance.

Exact result and runner hashes in the loader intentionally fail closed on
any source, code, receipt or catalog identity change. Without the option the
existing renderer remains unchanged. A new independently reviewed aggregate
requires new pins rather than a user-overridable checksum.
