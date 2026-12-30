# Operator-local Li FCS-MPCC receipt-bound evidence

Li/Song DOI 10.3390/en19235672 has a source-scoped 36-case native
benchmark emitting receipt, result and trace. It does not emit a
generated algorithm model, Model View, source-manifest hash or
EvidenceLib ledger. Do not infer topology, formal model confirmation,
author experimental reproduction or original waveform comparison.

An operator with an authorized existing output may provide the independently
retained byte SHA-256 of receipt.json (not a digest read from the same archive):

```sh
python -m tools.workbench.paper_experiments --catalog catalog.json \
  --output /private/new.html --include-historical \
  --fcs-evidence /private/existing-fcs-result \
  --fcs-receipt-sha256 PREVIOUSLY_TRUSTED_RECEIPT_SHA256 \
  --fcs-case Llow/ACSMDO
```

All three options are required. The case is a recorded mismatch/mode pair
(e.g. nominal/conventional, Llow/ACSMDO). The verifier checks canonical
receipt/result bytes, exact catalog entrypoint and pinned native PMSM and
dependency code hashes, artifact sizes and hashes, all 36 case identities
and 32,400 ticks, finite samples, switching/current handoffs, vector
identities, reference epochs and case/mismatch summaries. It never executes
a simulation or regenerates an independent reference. The exact-integration
error is the existing receipt-bound recorded error. Nominal/actual-case
parameters are explicitly from verified code constants, not hardware data.

The selected case displays derived geometry for sampled q-current and
reference on the same clock, with the interval endpoint distinct. Six of
eight ACSMDO mismatch comparisons worsen; negative results are retained.
No raw CSV/source bytes, private path, active code, fabricated graph or new
evidence store is included. This local/private output must not be published.
No historical gate or existing catalog evidence-unavailable label is
promoted. LC/SCARA ledger-backed panels may coexist with this distinct
receipt-bound panel.
