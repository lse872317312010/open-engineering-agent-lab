# Private Frikha sampled dq-only numerical projection

Optional selected-artifact projection for existing DOI 10.3390/en19215286.
The original bundled static Table10 catalog entry and review status remain
unchanged. New auxiliary inputs are exact operator-local VOR and reviewed
aggregate. The oversized 28,935,658-byte source is verified with a bounded
1 MiB streaming hash; original generic 20 MiB rejection is shown and the
generic input limit never changes. Four exact core files, canonical source
entry, reviewed native code and result identities are required before
displaying quantitative evidence.

```python
from tools.workbench.paper_frikha_dq_sampled_evidence import (
    load_frikha_dq_sampled_projection, render_local_frikha_dq_sampled,
)
p = load_frikha_dq_sampled_projection(result_path, result_sha, pdf_path, canonical_row)
fragment = render_local_frikha_dq_sampled(p)
```

Shows Table8 source numbers plus no-delay/exponential-delay/Padé1/Padé2
conditional interpretations, actual 10 kHz native sampled scalar
counterexample, all eleven bounded dq experiments with five source-map
domain stops (and missing tails), guard of native physical state and converged
inversion current (not internal Newton trials/finite-difference polynomial
probes), source 20 kHz PWM as context only,
normalized conditional balanced RMS versus actual Table13 measured
aggregates, and conditional voltage versus tracking counterexample.
THD labels remain source only; no inferred THD/full six-phase/hardware or
raw data. No PDF/image/trace inclusion or local path exposure.

Actual panel tests use OEAL_FRIKHA_DQ_PDF and OEAL_FRIKHA_DQ_RESULT
with PYTHONPATH=src:.:tests.
