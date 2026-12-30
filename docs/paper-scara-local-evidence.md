# Operator-local SCARA static evidence

The catalog's public-default HTML still does not load any experiment evidence.
For the canonical Boschetti/Sinico DOI 10.1007/s10846-025-02303-7, an operator
with an existing authorized output of the reviewed offline
`experiments.boschetti_scara` benchmark may opt in:

```sh
python -m tools.workbench.paper_experiments --catalog catalog.json \
  --output /private/new.html --include-historical \
  --scara-evidence /private/existing-scara-output \
  --scara-ledger-sha256 PREVIOUSLY_TRUSTED_LEDGER_SHA256 \
  --scara-case reciprocal
```

All three SCARA options are required. The other convention is `printed`;
the failure of that convention's Eq.42–43 gravity comparison is preserved.
The LC options may coexist, yielding two distinct canonical paper panels.
The output must be new, private and locally authorized. Do not publish
the opt-in report; the author data archive has not been authorized or used.

The verifier binds the operator's independently retained digest to the
existing EvidenceLib record, checks the catalog entrypoint and exact producer
source/native dependencies, rebuilds the existing Model View linkage, and
verifies the selected variant's model/source/spec/input identity and run
receipt, compiled CSV and independent reference CSV. It also checks the
distinct reciprocal friction placement stream's byte and canonical content
digests and same speed input list. This is selected-file consistency, not
independent rerun, adversarial-host attestation, or verification of every
unselected archived file.

The panel's torque comparison uses discrete **static** probe indices, not
physical time. It displays derived scatter geometry and numerical summaries
without embedding source or CSV bytes, private paths, or active code. The
reciprocal friction placement diagnostic is explicitly separate from the
selected ideal force/torque port probe. The nominal 1 ms grid is an indexing
convention, not a measured motion, controller schedule or bandwidth.
No plant trajectory, full coupled SCARA model, author reproduction,
hardware or historical scientific gate is promoted. Source/rights conflicts
and the existing catalog evidence-unavailable state remain intact.
