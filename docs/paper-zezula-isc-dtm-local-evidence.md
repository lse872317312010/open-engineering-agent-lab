# Private Zezula 2025 discrete-time ISC model evidence panel

Optional standalone operator-local projection, independently distinct from
the 2026 mitigation controller. Provide exact reviewed result identity,
authorized local source root and catalog row to `load_zezula_isc_dtm_projection`,
then call `render_local_zezula_isc_dtm`. The canonical DOI is lower case.
The loader verifies exact benchmark bytes, reviewed JSON, three source file
pins, selected official ZIP range/CRC record, and source aggregate relations.
No optional MAT decoder, numerical simulation, author code, source raw records,
or imaginary waveform is used by the projection.

Display the true source measured versus two source model prediction residual
tables (including pre-fault FIU noise), the independent one-step Rk4 outputs
from actual data and the retained wrong epoch, constant dq and missing
wire-inductance alternatives. Lower residual of k−1 does not settle hardware
timing. The source torque is post-processed; the source current measurement is
not independently obtained by this project. No full original DTM or hardware
acceptance is implied. Source manuscript is pinned arXiv v1, not VOR bytes.

Focused exact local test:

```sh
OEAL_ZEZULA_DTM_EVIDENCE_SOURCE=/absolute/source \
OEAL_ZEZULA_DTM_EVIDENCE_RESULT=/absolute/result.json \
PYTHONPATH=src:.:tests python -m unittest discover -s tests -p test_paper_zezula_isc_dtm_evidence.py
```
