# Kim multi-carrier supplemental local panel

Append this section to the existing Kim canonical DOI
10.3390/electronics15163510 (frontier_dec30/operator_local) prior
single-period panel. Do not change the canonical benchmark entrypoint,
previous evidence or scientific status. Operator-local source PDF and
independently rendered RGB page17/19 files, exact result and receipt,
prior/core/entry hashes are verified before presentation. No source image,
raw waveform, private input path or runtime solver in the HTML. Only
scalar display intervals, 15 conditional native aggregates, numerical
overlap counts and stated audit limitations.

```python
from tools.workbench.paper_kim_carrier_sequence_evidence import (
    RESULT, load_kim_carrier_sequence_projection,
    render_local_kim_carrier_sequence,
)
p = load_kim_carrier_sequence_projection(
    result, receipt, source_pdf, decoded_page_dir, RESULT, catalog_row
)
section = render_local_kim_carrier_sequence(p)
```

Use canonical absolute path identities; no linked/escaped artifacts.
Actual tests set OEAL_KIM_CARRIER_PDF, OEAL_KIM_CARRIER_PAGES,
OEAL_KIM_CARRIER_RESULT and OEAL_KIM_CARRIER_RECEIPT. Loader is stdlib-only,
normal/minimal actual tests3/3, source-free1+2 skips. No source timing
inference or full author/PLL/hardware reproduction.
