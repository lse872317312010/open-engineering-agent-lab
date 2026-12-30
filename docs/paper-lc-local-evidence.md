# Opt-in selected LC local evidence


The default paper catalog and HTML remain metadata-only. The operator can
opt into a narrow local evidence panel for the existing synthetic Li
LC-filter SPMSM benchmark (DOI 10.3390/en18112894). Use the **previously
trusted ledger object digest from its reviewed successful run**, not a new
digest supplied by the directory whose integrity is in doubt:

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_experiments \
  --catalog /local/catalog.json --output /private/new-local-view.html \
  --include-historical --lc-evidence /local/existing-lc-result \
  --lc-ledger-sha256 <previously-trusted-sha256> --lc-case table_zp
```

Omit all three LC flags for normal metadata-only output. The optional panel
appears only inside the canonical Li article; the catalog's receipt state,
historical gates and scientific/hardware acceptance remain unchanged. This
is **selected-file integrity**, not hardware validation, a benchmark rerun,
or independent verification of unselected run files. It requires the reviewed
checkout, a trusted filesystem and a ledger digest obtained out of band.
It verifies the exact ledger object, benchmark and replay source identities,
view graph/experiment against that object, selected source-bound compiled
model and input sequence, selected run receipt, independent reference bytes
and both controller/native CSV digests. It also checks the selected stream's
canonical SI identity and recorded epoch/port correspondence. Linked,
escaped, oversized, duplicate, mismatched or tampered evidence fails closed
before writing HTML. It does not execute an experiment or author code.

The panel renders only the recorded generated controller's hierarchy,
equations/parameters, recorded native signal labels/units, and a derived
static chart of sampled q current vs. the reference at the same recorded
clock. The endpoint sample is labeled separately, not moved to the prior
time plane. Unselected case files are not loaded. No raw CSV, original
source text, local source paths, model download, or active script is
embedded. The output is for authorized **operator-local use only**, not a
public distributable evidence bundle. It does not infer a physical signal
connection graph, unrecorded data, or a complete source-paper reproduction.
Cases that trip retain recorded failure status and are not promoted.

The optional full-output regression can be exercised using
`OEAL_LC_EVIDENCE_TEST_ROOT` and `OEAL_LC_EVIDENCE_TEST_SHA256` with an existing
authorized fixture. The default test constructs a bounded native two-case
fixture through existing helpers (SciPy optional), not an author experiment.
