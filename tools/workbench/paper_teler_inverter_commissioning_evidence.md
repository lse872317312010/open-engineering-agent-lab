# Complementary Teler Fig.2 local evidence panel

This private numeric projection is additive under the existing canonical
Teler DOI 10.2478/pead-2026-0002 (frontier_dec30, operator_local,
benchmarks/frontier_teler_current_estimators.py). Append this section to the
existing Fig.10/11 panel; do not replace or modify its scientific status.
The standalone attachment contract is:

```python
from tools.workbench.paper_teler_inverter_commissioning_evidence import (
    RESULT, load_teler_inverter_commissioning_projection,
    render_local_teler_inverter_commissioning,
)
projection = load_teler_inverter_commissioning_projection(
    local_result, local_receipt, local_source_root, RESULT, canonical_catalog_row
)
section = render_local_teler_inverter_commissioning(projection)
```

Strict reviewed identities: source PDF and fig2.rgb, result, receipt,
canonical old entrypoint and current benchmark/core bytes. All source/results
are read-only regular local files; no runtime source decoder, no rerun,
no new optional dependencies or report path disclosure. HTML contains only
reviewed derived scalar display intervals, 96 conditional native branch
aggregates (28 stopped prefixes), four conditional native epoch holds and
scope explanations. No source image/raw waveform, no author/hardware or
full model claim. The high-current conditional Vdc/T ratio and impossible
all-range interval do not separately identify Vdc or T. No changes to
shared renderer, catalog or prior panel.

Actual fixture test environment:
OEAL_TELER_IC_SOURCE (directory of exact article.pdf and fig2.rgb),
OEAL_TELER_IC_RESULT, OEAL_TELER_IC_RECEIPT. Source-free run skips only the
two actual-artifact tests; exact normal/minimal runs both pass three tests.
