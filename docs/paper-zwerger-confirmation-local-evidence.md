# Zwerger conditional source-body local confirmation evidence

This optional panel binds the exact historical fixed24 Group D Zwerger row
(DOI 10.1016/j.isatra.2024.12.037) from the existing `paper_inventory.inventory()`.
There is no catalog supplement for this paper; the caller must select the
canonical historical row rather than create a new registry/metadata entry.
No historical gate is altered.

`load_zwerger_confirmation_projection(root, ledger_sha, historical_row)`
verifies the reviewed wrapper report, actual model, source/code identities,
immutable EvidenceLib ledger, both CSVs, 200 sample clocks and simultaneous
state/output mapping, input sequence, recorded covariance positivity, all
24×19 independent relative comparison terms, and listing same-state negative.
It reuses the read-only He confirmation CSV helper and never runs a solver.

`render_local_zwerger_confirmation(projection)` displays only numerical
aggregates and hashes. Fig4 is approximate digitization and gain/process
noise are synthetic. The separate untuned guard failed at 18 ticks; different
speed/gain/schedule means no causal tuning claim. Body vs listing rate
ambiguity and covariance labels remain unresolved; no author identification,
HIL, physical clock or hardware acceptance. Source PDF and private paths
are not emitted. Set `OEAL_CONFIRMATION_ZWERGER` to the exact private wrapper
output directory for fixture tests; missing fixture explicitly skips them.
