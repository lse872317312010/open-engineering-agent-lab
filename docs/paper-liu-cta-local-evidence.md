# Operator-local Liu CTA Test 1 full-history evidence

This separate read-only projection uses the existing complete
four-branch Test 1 native receipt. It is not the Liu single-shunt
frontier projection and does not edit the general workbench.

The operator extracts the authorized **generated results only** archive
with SHA-256
`5162c5e33587da430c0e743a57dec24387cb7f5b86fc2967dbea449d36d387d3`
and supplies the directory containing `receipt.json` and four branch
JSONs. The source PDF identity and exact receipt
`d7df90f4794c900c5c02b26ab8d6c9aa3c76bf5ca53023c2a4e6502722439d6b`
are pinned. No original PDF, publisher figure, root/absolute artifact
path or raw source file is embedded.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_liu_cta_evidence \
    --root /operator/extracted-native-results \
    --out /operator/fresh-liu-cta.html
```

The projection verifies the core source identities, exact branch file
hashes and canonical JSON, source Table 4/branch summary and independent
retained-trace checks. It does not re-run a full native simulation.
The standalone static HTML contains source vs actual native peak
and settling values, negative Fig. 2 port branch, peak current,
voltage limiting/current-rating diagnostics and 4×743 retained samples.
Only time points are drawn, not invented interpolated paths. The
post-event error view is a subset of retained rows, the current view
shows the full retained time range. The omitted full-grid ticks contribute
to native extrema and digest but cannot be reconstructed from this
HTML. Neither complete original switching simulation nor independent
hardware/scientific acceptance is claimed.
