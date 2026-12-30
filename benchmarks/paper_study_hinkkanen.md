# Hinkkanen third reviewed paper-study adapter

This is a narrow extension of the existing checkout-local typed
`benchmarks.paper_study` contract, not a new solver, generic argv runner,
IR 0.2 registry or production admission. The Zhang and LC routes and
default artifact-inventory behavior remain unchanged.

DOI 10.1109/tia.2015.2495288. The source binding is the existing exact
bundled reviewed Aalto manuscript **transcription** (not an exact original
PDF or author raw data); the four pinned, recorded discovery fixtures
generate the exact existing metadata queue offline. Metadata identity is
not a publication or rights gate. External source roots and arbitrary
case/timing/parameter controls are refused. SciPy is required for the
existing block-exponential / independent stationary-flux integration;
without it the adapter fails before publication, with no substituted plant.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.paper_study \
 --doi 10.1109/tia.2015.2495288 \
 --study-id hinkkanen_syrm_eq24_native_v1 --case-id design4 \
 --output /private/new-hinkkanen-d4

PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.paper_study \
 --doi 10.1109/tia.2015.2495288 \
 --study-id hinkkanen_syrm_eq24_native_v1 --case-id design2 \
 --output /private/new-hinkkanen-d2
```

The existing `reproduce_hinkkanen.run` invokes paper-ingest, generate,
the common `confirm-algorithm` profile `hinkkanen-syrm-eq24`, and the
actual native generated controller/plant integration. The existing
`hinkkanen_review.verify_design` re-confirms the two scoped generated
models, actual controller receipts/state epochs, native streams and
ledger identity. It checks the independently specified current
recurrence and existing exact source assumptions without a new solver.

Both designs use the existing fixed-speed zero-PM SyRM with 200 Hz
electrical rotation and 0.5 ms clock, old sum, one delayed stationary
voltage word at next issue angle, zero initial current/voltage, and
the source schedule. Scope is **unsaturated electrical projection**;
no actual DC bus limit, PWM, free mechanical dynamics or hardware bench.
The four Design 4 native cases (nominal, rounded, half/double q inductance)
record 321 current samples including the true 160 ms endpoint, representing
320 physical intervals per case. The additional two intentionally wrong
epoch probes (old-angle and no-delay) record 45 early samples each and
are explicitly negative, not full-clock complete runs. Design 2 has two
native cases (literal equation and rounded table). It deliberately
retains the independent published Appendix B mismatch even though the
fixed compiled recurrences and numerical native reference agree.

The existing Design 4 component checks pass; Design 2's sole expected
failed check is appendix_b, with maximum discrepancy about 1.258217 pu.
The typed output preserves this failed component status and its negative
evidence rather than promoting a failed paper. Both model-confirmation
receipts are scoped; closed-loop admission and paper/hardware acceptance
remain blocked/not evaluated. Unexpected verified component failures
remain reported as failures.

The native benchmark's existing canonical ledger and all its raw model,
source/confirmation and stream files remain authority. The new output
root contains queue.json and exactly one d4 or d2 native evidence tree.
The adapter validates exact reviewed implementation/source hashes, source
metadata queue, expected nested inventory, and both scoped confirmation
ledgers and actual clock/stream associations before local atomic publication.

Verify the same selected case using the independently preserved existing
ledger digest:

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.paper_study \
 --doi 10.1109/tia.2015.2495288 \
 --study-id hinkkanen_syrm_eq24_native_v1 --case-id design4 \
 --output /private/new-hinkkanen-d4 \
 --verify-receipt ledger_object_sha256 PREVIOUSLY_TRUSTED_LEDGER_DIGEST
```

Verification re-executes the existing source-specific experiment and
independent review in a private temporary directory, compares the
complete expected nested inventory and artifact hashes, and rechecks
the original protected tree. No generic executable input, new evidence
storage, external network, or source redistribution is added.

Actual full-dependency tests set OEAL_HINKKANEN_STUDY_ACTUAL=1. They
run both designs fresh, independently re-execute each, preserve each
actual receipt and the Design 2 Appendix B negative, and reject bad
source override, ledger, unexpected files, altered queue and wrong
timing trace. Minimal environment tests exercise explicit SciPy
blockage and unchanged typed routes; no synthetic fallback.
