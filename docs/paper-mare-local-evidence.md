# Private Maré frequency evidence panel

This adjunct displays the existing source-pinned Maré analytic evidence
(DOI 10.3390/aerospace9060314) under its canonical paper article. It is not
a standalone viewer, new solver, physical bench or public data store.

Operator-local callable interface:

```python
from tools.workbench.paper_mare_evidence import load_mare_projection, render_local_mare

projection = load_mare_projection(
    result_path, previously_trusted_result_sha256, exact_source_pdf, canonical_catalog_row
)
html_fragment = render_local_mare(projection)
```

The row must match the reviewed DOI, operator-local policy, specific
benchmark module path and exact entrypoint hash. The loader validates the
actual supplied result digest, exact original authorized publisher PDF and
reviewed benchmark bytes; the existing bounded Eq5/Eq10 analytic function
is re-evaluated and the entire canonical report byte-compared. Even an
edited JSON with a newly supplied self-calculated digest cannot pass the
analytic comparison. A linked or missing source/result, wrong entrypoint,
inconsistent identity, altered scope/gates, duplicate JSON key or nonfinite
value fails closed.

The private fragment displays four actually recorded conditional normalized
frequency cases and seven actually recorded sampling-ratio cases. It
distinguishes:

- tracking −45 degrees, tracking −3.0103 dB, open-loop unity and phase margin;
- source page 7 chart-ratio product vs literal expression division, and
  page 5 text/figure axis conflict; no invented corrected author case;
- the published Eq17 upper-bound glyph, the Eq12-derived lower bound and
  exact printed Eq10 counterexamples, independent Butterworth magnitude;
- dimensionless normalized continuous-time source frequency versus
  sample-ratio arithmetic, never a measured physical Hz clock.

No sampled frequency curves, time waveforms, dynamic plant topology,
generated controller or measured actuator result are fabricated. Source
PDF/data are kept private. Only digest references and bounded numeric
report values are included. The existing paper workbench default renderer,
catalog, B1, historical four-gate status and scientific/hardware scope
are untouched.

Actual tests set OEAL_MARE_PANEL_RESULT, OEAL_MARE_PANEL_SHA256 and
OEAL_MARE_PANEL_PDF to local authorized result, independently trusted
digest and exact source PDF. Tests cover repeat rendering, phase/magnitude/
unity separation, sample-lag negatives and fail-closed source/catalog/
rehashed-result/clock/gate/tamper rejection, full and minimal dependencies.
