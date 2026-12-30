# Laksar five-phase operator-local projection

The explicit `load_laksar_fivephase_projection(result_path, result_sha, source_root, catalog_row)`
and `render_local_laksar_fivephase(projection)` adapter checks the separately reviewed
canonical result SHA against the exact catalog DOI/entrypoint code and all 12 local
source identities. It does not rerun or decode the model and has no scipy dependency.
It displays only aggregate source map checks, cross-asset selector/denominator/limit
diagnostics and two scope channel harmonic summaries; no raw maps, waveform arrays,
or source code. The source fit-map binding, exact VOR bytes, Ch7 physical DAC conversion,
Tek000 original figure operating point and control clock remain unconfirmed. Numerical
source checks are not an original closed-loop or independent hardware experiment.
The selected waveform members were extracted from official archive ranges; the full
waveform archive MD5 was not computed.

Focused tests:
```sh
OEAL_LAKSAR_EVIDENCE_SOURCE=/absolute/source \
OEAL_LAKSAR_EVIDENCE_RESULT=/absolute/result.json \
PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_laksar_fivephase_evidence.py
```
