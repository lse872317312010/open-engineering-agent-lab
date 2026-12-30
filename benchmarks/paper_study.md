# Two-paper checkout-local execution contract

The constitution favors verified deterministic domain execution and thin
reuse, not a new capability router, general agent harness or solver.
This is a deliberately small checkout-only reference for two reviewed
**generated-controller native fixed-speed** studies. It does not run the
metadata catalog's documented argv, select arbitrary imported modules,
accept source code/callbacks, permit shell commands, download assets or
expose unreviewed gain/timing/configuration knobs.

Existing discovery, source ingress, anchored spec compiler, controller-only
run-algorithm, and profile-specific confirm-algorithm remain unchanged.
The latter currently implements Fang and Hinkkanen scoped model confirmation;
it cannot certify an arbitrary paper merely because it compiled. StudyTools
and IR 0.2 continue to cover their actual registered physical profiles.
Neither this checkout-only interface nor catalog metadata extends that
registry. Installed package metadata still works without benchmark files.

## Exact reviewed cases

| DOI | study ID | case ID | source |
|---|---|---|---|
| 10.3390/en13061458 | zhang_eq10_scheduled_fixed_speed_v1 | 12000-500-1.0-oracle, 12000-1000-1.0-oracle, 12000-500-1.0-no_delay | exact operator-local PDF/four figures and bundled reviewed transcription |
| 10.3390/en18112894 | li_lc_native_v1 | all-reviewed-29 | bundled reviewed transcription, **not exact publisher PDF or original data** |

Kang SVS numerical/static equilibrium is deliberately **not admitted**,
rather than labeling a static probe a dynamic experiment. Additional
source-ready paper adapters must be reviewed and conform independently.

```sh
PYTHONPATH=src:. python -m benchmarks.paper_study \
 --doi 10.3390/en13061458 --study-id zhang_eq10_scheduled_fixed_speed_v1 \
 --case-id 12000-500-1.0-oracle --source-root /private/zhang-source \
 --output /private/new-zhang-output

PYTHONPATH=src:. python -m benchmarks.paper_study \
 --doi 10.3390/en18112894 --study-id li_lc_native_v1 \
 --case-id all-reviewed-29 --output /private/new-lc-output
```

Zhang calls the existing single-case source-native executor (1000 native
periods only) and its original protected receipt. The LC adapter calls the
existing full native experiment code once, preserving all twenty-nine
controller/plant cases including guard-stopped wide_zc, wide_ec and
wrong_sensor, clipped/pre-limit and other model/timing/port perturbations.
It checks the exact reviewed native/controller/compiler/source implementations,
original generated models, scoped source transcription, ledger, and actual
clock/stream/model identity for every case using the existing LC loader.
The LC extra physical port probe and nested run artifacts are retained in
the 242-file exact output inventory. SciPy is a real LC dependency; absence
fails closed before writing an experiment rather than substituting another
solver. Source-root is prohibited for LC because the original PDF was not
verified by this adapter. Unexpected component check failure is preserved
and reported as such if the underlying native run publishes complete
verifiable evidence; a broken execution is not promoted.

Output is an atomic private directory plus a typed JSON reference. The
reference distinguishes the Zhang receipt file SHA-256 from the LC
canonical EvidenceLib ledger object SHA-256, and points to actual artifact
identities, model/trace, source type, sample clock, case-level scopes and
recorded metrics. It is not a competing durable ledger, a fabricated common
SimulationResult, new scientific acceptance or public artifact listing.
No raw source, private absolute paths or arbitrary URLs appear in it.

For verification, preserve the initial returned receipt SHA independently
and use the same source/checkout/dependencies and output directory:

```sh
PYTHONPATH=src:. python -m benchmarks.paper_study \
 --doi 10.3390/en13061458 --study-id zhang_eq10_scheduled_fixed_speed_v1 \
 --case-id 12000-500-1.0-oracle --source-root /private/zhang-source \
 --output /private/new-zhang-output \
 --verify-receipt receipt_file_sha256 PREVIOUSLY_TRUSTED_DIGEST

PYTHONPATH=src:. python -m benchmarks.paper_study \
 --doi 10.3390/en18112894 --study-id li_lc_native_v1 \
 --case-id all-reviewed-29 --output /private/new-lc-output \
 --verify-receipt ledger_object_sha256 PREVIOUSLY_TRUSTED_DIGEST
```

Verification is a fresh native re-execution and exact artifact/receipt
comparison. LC verifies the original canonical ledger and all 29 model/
stream associations, then re-executes in a private temporary directory and
compares the exact nested inventory/digests, then rechecks original evidence.
The returned current environment includes Python/NumPy/SciPy versions;
historical LC record itself does not assert a SciPy version. No new raw
artifact copies are persisted during verification. Wrong DOI/study/case,
receipt type/hash, unavailable source, linked or extra artifacts, model or
trace identity mismatch and unsupported dependency fail closed. The
implementation is a local integrity boundary, not an adversarial-process
attestation. Existing B1, historical four gates, original numerical claim,
author hardware and scientific acceptance are unaffected.

Tests: OEAL_ZHANG_EXECUTE_SOURCE points to authorized exact source bundle;
OEAL_LC_PAPER_STUDY_ACTUAL=1 enables full native LC rerun tests where SciPy
is installed. Minimal dependency environment explicitly exercises the
unsupported-SciPy blockage and actual Zhang native run, never a substituted
LC solver.
