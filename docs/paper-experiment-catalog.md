# Paper experiment entrypoints (read-only catalog)

The catalog is a deterministic routing projection of the reviewed entrypoints in
a reviewed base snapshot. Each entrypoint SHA pins its reviewed bytes,
including additions relative to that base; the catalog is not a claim that
every entrypoint existed at the earlier base commit. It does not replace the
paper discovery queue, the fixed24 / classic36 historical inventory, the model
compiler, studies, or evidence ledger. Its row count is **not** a coverage or
acceptance count.

From a trusted checkout (or installed OEAL package for metadata only):

```sh
PYTHONPATH=src:. python -m oeal paper-experiments
PYTHONPATH=src:. python -m oeal paper-experiments --doi 10.1109/41.564157
PYTHONPATH=src:. python -m oeal paper-experiments --queue /private/queue.json
```

A supplied queue must be a valid `paper-discover` queue, not a hand-written
list of candidates. Its existing batches and hashes are checked by the same
queue validator. The catalog joins by normalized DOI, preserves queue metadata
only, and keeps unmatched reviewed entries (including Leggate's classic
1.3). Standalone mode needs no queue. Historical cohort pointers are read-only:
follow their documented `benchmarks.paper_inventory` lookups for canonical
scientific state; this projection does not change old PDF or model gates.

Each row gives source status, documented scope/remaining gate, rights, local
input prerequisites, existing benchmark module and argument vector, a pinned
entrypoint-file SHA-256 from the reviewed base, documentation, and expected
artifact names. The entrypoint descriptor's content hash is deterministic.
Its byte pin identifies the entrypoint file, not every imported dependency or
the execution environment. Compare the file to the expected hash and review
its documented source/receipt checks before running. The command vectors use
placeholder tokens, not substitutions or shell syntax. The catalog does not
run them, open caller source data, download anything, import author code,
inspect private files, or produce a benchmark receipt. Benchmarks require the
repo checkout and their documented dependencies.

- **Bundled:** documented executable uses repo-contained code/transcriptions,
  not a claim of original author data or successful execution.
- **Operator local:** exact sources and rights must be supplied and checked by
  the existing benchmark. CREATOR remains CC BY-NC 4.0 private research only;
  Kurniawan's hardware permission is not the data license.
- **Blocked:** metadata/source evidence can be listed, but no command or
  expected artifact is offered. OpenMCT is blocked even in a discovery queue.

Read each linked document for input format, replay/verify semantics, output
restrictions, failure retention and numerical scope. Shared delay-suite
commands are one invocation covering multiple separate DOIs; do not execute
the same command once for each row. Existing CLI-published LC and SCARA
view/ledger outputs provide their actual model topology and evidence, not a
synthetic aggregate topology. Until a specific verified local receipt is
inspected, evidence remains `not_loaded_or_verified`.

The four experimental gates and scientific acceptance are never elevated by
this catalog. Exact online text (Leggate/Albu) is deliberately distinct from
a raw exact PDF digest, and private-author data readiness is never inferred.

## Offline human-facing view

The same catalog is the only capability authority for the offline projection:

```sh
PYTHONPATH=src:. python -m oeal paper-experiments --queue /local/queue.json > /local/catalog.json
PYTHONPATH=src:. python -m tools.workbench.paper_experiments \
  --catalog /local/catalog.json --output /fresh/paper-experiments.html
```

The view distinguishes all three cohorts and every gate; it displays
queue joins as metadata only. It validates the saved catalog against the
reviewed manifest, escapes labels, does not run commands or load private
receipts, and never invents unrepresented model topology or signals.
Use the actual benchmark-published model view and evidence objects when
the operator has verified them. A saved catalog from a different manifest
must be rendered with its corresponding reviewed checkout.

To combine the original 24 fixed and 36 classic papers with the 24 frontier
papers, append `--include-historical` to the HTML projection. It reads the
canonical pinned inventories, preserves all 240 historical gate values, and
embeds the five overlapping catalog supplements without counting them twice.
The 67 metadata candidates are a separate count and appear only when the
catalog joins the verified local discovery fixtures. The original classic
raw-PDF status remains separate from additional online-text observations.

The existing A/B replay pins the scientific CLI source and downstream
reviewed evidence inventories. The new read-only command is routed through
a thin package entrypoint; all previous commands are delegated to the
unchanged scientific CLI. No historical source digest, threshold, or trace
layout is replaced. The installed `oeal` command and `python -m oeal`
use the same router.

### Dec 30 archive-to-entrypoint consolidation

The six previously archived frontier scopes now each have a reviewed bounded
entrypoint: Wan voltage-hold overmodulation, Wen offline RLS, Li FCS-MPCC,
Zhu sixth-harmonic compensation, Sarigiannidis field weakening and Zhao
voltage compensation. The 29 catalog identities are unchanged; the number
of documented repository entries is 14, operator-local entries 9, and
entries without a callable benchmark 6. The 84-paper workbench and 67
metadata candidates are separate counts. These conditional experiments
retain all negative cases and are not full original numerical or hardware
acceptance. Commands only route to reviewed modules; the catalog remains
read-only and non-executing.
