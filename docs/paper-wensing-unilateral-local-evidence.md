# Wensing classic 8.2 private passive-impact aggregate evidence

Standalone read-only APIs:
`load_wensing_unilateral_projection(result_path,result_sha,pdf_path,catalog_row)`
and `render_local_wensing_unilateral(projection)` in
`tools.workbench.paper_wensing_unilateral_evidence`.
Use normalized absolute operator-local paths. Exact trusted result
SHA-256 `354fa7d0558bcc10b858abca85146901eaba6540658a27de6cd186e932e47940`,
author proof PDF SHA-256
`839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4`
(4,871,537 bytes). The original author proof exceeds the common small
artifact size limit, so this dedicated reader checks its exact byte
count before hashing. The canonical catalog row must bind lowercased
DOI `10.1109/tro.2016.2640183` (the reviewed result preserves the source
DOI case), classic36 / group classic / 8.2, operator_local, module
`benchmarks.classic_wensing_unilateral`, path
`benchmarks/classic_wensing_unilateral.py`, reviewed code SHA-256
`515a0cd0ebf72a907bda3f2aee70bad6aa40593b59a81067203919f51bb5d3bc`.
Wrong identity, modified/resealed JSON, wrong PDF and linked paths
reject. Root owns canonical catalog/shared renderer wiring.

The panel displays all 20 actual aggregate rows, 275,000 RK4 steps,
source Eq.13 first compression peak vs native sampled peak,
minimum reaction, negative reaction impulse, release and subsequent
positive zero-crossing/recontact timings, center-point refinement and
independent analytic/mass/compiled-frequency/energy/impulse checks.
Source bilateral attached spring is not declared erroneous; the
unilateral ground law is a new explicit engineering assumption.
The 250 ms negative impulse is tensile model reaction, not measured
terrain force. Bilateral second positive crossing is not a physical
recontact; the new ideal unbonded ground result is not an actual
robot gait. No raw source, local path, waveforms, invented timeline
or new execution is shown. Full original robot force-control and
hardware acceptance remain unverified.

Actual test (no SciPy/native run needed):
```sh
PYTHONPATH=src:. OEAL_WENSING_EVIDENCE_RESULT=/path/to/result.json \
  OEAL_WENSING_PDF=/path/to/author-proof.pdf python -m unittest discover -s tests \
  -p test_paper_wensing_unilateral_evidence.py -v
```
See `docs/classic-wensing-unilateral.md` for the independent native replay.
