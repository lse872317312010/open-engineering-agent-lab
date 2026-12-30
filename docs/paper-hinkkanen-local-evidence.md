# Hinkkanen private Design 4 / Design 2 evidence adjunct

Optional source-bound HTML fragment for one actual verified Hinkkanen
Design 4 or Design 2 output root, attached to the canonical paper article.
This is not a separate viewer, a new native solver, or a raw-paper/data
publication. The two design ledgers remain separate.

```python
from tools.workbench.paper_hinkkanen_evidence import (
    load_hinkkanen_projection, render_local_hinkkanen,
)

p4 = load_hinkkanen_projection(
    actual_design4_root, trusted_design4_ledger_sha256, "design4", canonical_catalog_row
)
p2 = load_hinkkanen_projection(
    actual_design2_root, trusted_design2_ledger_sha256, "design2", canonical_catalog_row
)
html_fragment = render_local_hinkkanen(p4) + render_local_hinkkanen(p2)
```

An operator-local existing output includes the actual queue.json and
d4 or d2 native experiment directory (as produced by the reviewed
typed paper-study execution or the equivalent original benchmark).
Use its independently trusted ledger SHA, not a self-reported arbitrary
digest. The catalog row must bind DOI 10.1109/tia.2015.2495288, bundled
reviewed transcription scope, exact benchmarks/reproduce_hinkkanen.py
entrypoint path and SHA. The exact Wave32 source-review adapter,
original benchmark, queue/transcription and scoped implementation pins
must match. No new source PDF is read or reproduced.

The loader reuses the existing reviewed native-study evidence checker
and hinkkanen_review.verify_design. It re-confirms the actual
source-bound models and their confirmation ledgers, controller-native
port/epoch pairing, immutable evidence ledger, exact file inventory,
recorded stream shape/units/hash, and actual input schedule. It also
checks the existing recorded Eq32 analytical target for Design 4.
This is not fresh native integration or a new reproduction; no call to
the original bench.run or bench.simulate is made during the panel load.
SciPy is a genuine import dependency of the existing evidence review and
absence is explicitly blocked, never substituted with another verifier.

The fragment displays actual recorded:

- source-transcription, queue, code, generated-model and confirmation
  ledger identities; the source is reviewed Aalto transcription, not
  exact original author PDF or original experiment;
- four Eq24 scalar equation nodes in the existing generated descriptions,
  not an invented Simulink topology or dynamic mechanical model;
- Design 4 nominal, rounded, Lq half/double and Design 2 nominal/rounded
  actual d/q sampled currents and requests, with 321 samples / 320
  intervals and the 160 ms observation endpoint retained;
- actual sample rows k=40,41,42,320 with issued voltage, prior stationary
  word and old current sum, illustrating the source-aligned one-period
  command load and observation-only endpoint;
- Design 4 wrong-old-angle and no-delay probes (45 recorded rows, last
  observation 22 ms), actual same-window nominal/analytical-target
  comparator and per-probe Eq32 error; no fabricated continuation;
- Design 2 sole Appendix B failure, approximately 1.258216987 pu, retained
  alongside scoped model recurrence/native numerical evidence, never
  transformed into an author-paper acceptance.

SVG geometry is derived only from actual verified sampled values
(the analytical target is explicitly identified). No raw CSV/source file
or private filesystem path is embedded. Source operating conditions
remain the known 200 Hz fixed electrical rotation, 2 kHz sample clock,
100 Hz design bandwidth, unsaturated zero-PM SyRM electrical projection;
100 Hz is a design target, not a measured sweep. No physical DC-bus
limit, actual PWM/duty, free mechanical dynamics, or hardware claim.
Historical science, paper, B1 and hardware gates are unchanged.

Actual tests set OEAL_HINKKANEN_PANEL_D4_ROOT,
OEAL_HINKKANEN_PANEL_D4_SHA256, OEAL_HINKKANEN_PANEL_D2_ROOT and
OEAL_HINKKANEN_PANEL_D2_SHA256. Tests verify both actual archives,
repeated derived SVG geometry, absence of native rerun, exact endpoint
and negative windows, wrong catalog/ledger/design/alias/confirmation/
trace rejection, and explicit SciPy blockage in minimal environment.

### Opt-in same-case port navigation

The original panel and default HTML remain unchanged. Use the existing
loader to select one already verified main case:

```python
projection = load_hinkkanen_projection(
    actual_design4_root, trusted_design4_ledger_sha256, "design4",
    canonical_catalog_row, port_case="nominal"
)
html_fragment = render_local_hinkkanen(projection)
```

Static anchors link actual generated model equation dependencies and
source-transcription coordinates to same-case parameters, model and
confirmation/controller-trace/native-stream hashes, clock and recorded
A/V curves, with reverse links. The existing review already checks the
native mapping: sampled references/current, old sums, issued commands
and previous applied voltage. No inferred physical topology. Next sum
means the next row, not the same row; terminal observation has no next
physical interval. Unrecorded internal values are not plotted.
The printed versus nominal/half/double models remain separately bound.

Only existing verified model metadata and already loaded native samples
are used. No new source/raw input, solver, JS or physical run. The
negative/analytical streams remain in the original unchanged panel and
are excluded from the main-case navigation. The existing SciPy reviewer
is required; missing dependency fails closed. New links are local HTML
fragments only. Default CLI stays unchanged until the operator opts in
via the existing loader API.
