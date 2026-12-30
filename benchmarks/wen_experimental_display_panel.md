# Private Wen Fig10–16 aggregate projection

Optional selected-artifact projection for existing Wen DOI 10.3390/en19163745.
The canonical catalog row and prior bundled `benchmarks.frontier_wen_rls`
entrypoint remain unchanged. The new auxiliary PDF/result inputs must be
operator-local. This projection checks the exact reviewed result digest,
PDF size/hash/magic via bounded streaming, both existing and new source-code
hashes, exact canonical row identity, pinned raster digests, scope/case
inventory, and independently reconciles numerical interval arithmetic.

API:
```python
from tools.workbench.paper_wen_experimental_display_evidence import (
    load_wen_experimental_display_projection,
    render_local_wen_experimental_display,
)
projection = load_wen_experimental_display_projection(
    result_path, reviewed_result_sha256, pdf_path, canonical_catalog_row)
fragment = render_local_wen_experimental_display(projection)
```

No external paper fetch, rendering of source visuals, simulation execution,
raw data, traces, URLs for local paths, or source image export occurs in the
panel. Exact source-only numbers distinguish original body and graphic
THD, incomplete FFT band, source undefined torque ripple normalization,
wide interval sensitivity, both Fig13 steps, separate Fig14 clocks, and
uncertain half-flux/half-resistance comparison. No author instability,
raw waveform acquisition, or complete hardware replication is claimed.
Retain original scientific/hardware acceptance flags as false.

For focused source/HTML tests, set OEAL_WEN_DISPLAY_PDF and
OEAL_WEN_DISPLAY_RESULT to exact authorized local source and reviewed
aggregate, with PYTHONPATH=src:.:tests. The panel does not require Poppler;
the actual source replay test explicitly requires it.
