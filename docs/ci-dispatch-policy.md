# CI dispatch: targeted checks, not duplicate builds

- Dual-trigger workflows validate feature commits via pull requests and run again on
  integration to main. On non-main branches without a PR, use the existing manual
  dispatch if evidence is needed; an arbitrary branch push is no longer an implicit
  request to run every general benchmark.
- New automatic concurrency groups are scoped to workflow, event and ref; newer
  automated commits supersede older in-flight work in that scope. Explicit
  manual requests have a run-specific key. Publishing workflows and the existing
  manual-only endurance replay were not modified.
- Thermal observation is the first evidence-backed source separation. The fixed
  main source tree at `63a51a0852e6caf273b2c51c1d3c9d3a17cc48a9` had 346 Python
  files in src/benchmarks/tests. A literal reference scan found the module itself,
  its dedicated test and `benchmarks/fit_msl_identification_robustness.py`. Generic
  CI, thermal observation and MSL identification robustness remain on this module
  for both PR and integration events; unrelated broad pipelines exclude only this
  module. Other shared code and dependency manifests retain conservative coverage.
- Job bodies, independent verification, artifacts, permissions and manual
  dispatch flags remain unchanged. No new hosted workflow is added.

Run the offline guard from repository root using a Python environment with
PyYAML 6.0.3 installed: `python tools/check_ci_dispatch.py`. This is a static,
representative GitHub glob-policy check, not GitHub event delivery or proof of
required-check settings. GitHub file-list limits and historical PR heads can
differ from the simulated cases; existing queued runs are not modified by it.

## Exact read-only paper catalog exception

The ten long physical workflows exclude only
`src/oeal/data/paper-experiments.json` immediately after their existing
`src/**` trigger. The catalog is loaded by the dedicated, lazy-routed
paper-experiments CLI and renderer, not a physical model or native plant.
Ordinary CI remains mandatory for catalog updates. A change to any other
previously covered source path, unknown new source/data file, dependency,
or shared physical code still activates the same physical workflows even
if the catalog is also changed. If a physical consumer is introduced,
remove the exception and review the dispatch dependency boundary before
admitting it. The tests check the direct Python-consumer boundary.

Existing workflow-only push/PR asymmetry, job commands, physical acceptance
gates, manual dispatch, and packaging marker remain unchanged. The static
matcher cannot establish hosted path matching under GitHub's server-side
large-diff limits, or branch-protection required-check settings. Previous
physical evidence remains bound to its actual generating revision.

## Ordinary CI auxiliary steps

Ordinary CI still lints and runs the complete unit suite in every matrix. The
3.12 native-view and historical replay detectors exclude the same exact read-only
catalog JSON from their Git pathspecs. This avoids regenerating independent
physical/historical evidence for an index-only change. No other source, unknown
path, dependency, fixture, or workflow path is excluded by this refinement.
A missing/invalid base, failed fetch/diff, or manual dispatch retains both
auxiliary gates. The existing tests verify the catalog consumer boundary and
run the detector itself against a disposable Git index, with no network access.
