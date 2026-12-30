# Execute one protected Zhang Eq10 source-bound study

Unlike the archive-only scheduled replay, this entrypoint performs a new
1000-period native generated-controller/plant run for one reviewed fixed case
using the existing `frontier_zhang_flywheel.run_case` implementation. There is
no new solver, unrestricted callback, generic command runner, IR 0.2 dispatch,
B1 acceptance or author/hardware claim.

```sh
PYTHONPATH=src:. python -m benchmarks.zhang_study_execute \
 --source-root /private/authorized-exact-zhang-source \
 --out /private/fresh-output \
 --case 12000-500-1.0-oracle
```

The source root contains the exact reviewed source.pdf and four original
figure assets (fig013.jpg, fig016.jpg, fig019.jpg, fig022.jpg). Source,
transcription, original benchmark and native dependency identities are
verified; figure bytes are pinned without a new chart comparison. No source
assets or raw output are redistributed, and the adapter uses no network.
The existing strict PDF text extraction policy and reviewed transcription
remain unchanged. No Pillow is needed for this bounded current replay.

The immutable profile has three case options:

- 12000-500-1.0-oracle: nominal delayed, 0 clips;
- 12000-1000-1.0-oracle: delayed high gain, 4 clips and Eq25 disagreement;
- 12000-500-1.0-no_delay: explicit source timing negative (epoch 0).

The actual source fixture clock is 200 us, 1000 intervals, 12 integration
substeps per native interval and the five source reference levels
0/-6/-12/-6/0 A at ticks 0/100/350/600/850. One physical current sample is
recorded for each left endpoint and the actual interval-end current at
0.2 s is retained separately. The nominal delay has a nonzero preloaded
stationary word at epoch -1. No invented mechanical state, PWM duty, author
ESO or hardware measurements enter the result. Existing independent
controller/hold/closed current recurrence checks and the separate
scheduled-reference metric are used on the exact serialized trace.

Fresh atomic output contains only generated.json, trace.csv, result.json
and receipt.json. The receipt records the protected model identity, exact
implementation and artifact hashes. The generated controller description,
source bundle and implementation identities, native summary and independent
metrics are in result.json. The CLI returns the new receipt digest; preserve
it outside the output directory for subsequent verification.

```sh
PYTHONPATH=src:. python -m benchmarks.zhang_study_execute \
 --source-root /private/authorized-exact-zhang-source \
 --out /private/fresh-output --case 12000-500-1.0-oracle \
 --verify-only --expected-receipt-sha256 PREVIOUSLY_TRUSTED_RECEIPT_SHA256
```

Verification re-executes the existing source model, compares all canonical
bytes, and requires the previously trusted receipt hash. Existing output
cannot be silently overwritten. Wrong case, source, receipt, trace,
additional files, linked source/output or missing source figure fail closed.
This protects local reproducibility, not a compromised host.

Actual execution tests are opt-in through OEAL_ZHANG_EXECUTE_SOURCE
(the exact local bundle) and optionally OEAL_ZHANG_EXECUTE_ARCHIVE
(the original protected twelve-case archive; compare all selected generated
model/trace bytes against it). Tests exercise all three fresh executions,
independent exact verification, deterministic second nominal execution and
tamper cases under full and minimal dependencies.
