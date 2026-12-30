# Private Chen IDV/AFFRLS numerical projection

Optional selected-artifact projection for existing DOI 10.3390/act15090495.
The original geometry/source canonical row and earlier private evidence
remain unchanged. Require exact operator-local PDF and reviewed aggregate,
source and native code identities, six exact prior core hashes and canonical
row. The projection neither executes the native model nor reads raw
experimental data; PDF identity is checked by dedicated bounded stream.

```python
from tools.workbench.paper_chen_idv_affrls_loop_evidence import (
    load_chen_idv_affrls_loop_projection, render_local_chen_idv_affrls_loop,
)
p = load_chen_idv_affrls_loop_projection(result_path, result_sha, pdf_path, canonical_row)
fragment = render_local_chen_idv_affrls_loop(p)
```

Displays all eleven native conditions and 99 offline regressions, exact
causal Euler-equivalent oracle vs physical start-mean/dq integrated voltage,
uncertain Eq21/Eq24 index interpretation and explicit no future sample,
unknown actual AFFRLS gains, stale projection/ripple and tracking-vs-ID
counterexample. Preserves source simulation and hardware tables separately:
no synthetic THD, raw source or claim actual physical validation.
Actual panel tests use OEAL_CHEN_AFFRLS_PDF and OEAL_CHEN_AFFRLS_RESULT
with PYTHONPATH=src:.:tests.
