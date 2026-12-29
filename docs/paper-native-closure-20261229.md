# Native paper experiments — 2026-12-29, first integration slice

The fixed research cohort is the [24-DOI queue](paper-round2-20261228.md). The
[discovery queue](paper-discovery.md) has 43 observations, of which three overlap
with that cohort; its union is 64 distinct DOIs, including 40 additional candidates.
These are not 64 reproduced papers. The additional SyRM study is a scoped
experiment, while the other 39 additional entries are metadata-only.

This slice preserves all scientific-admission and hardware gates. The eight A/B
studies use existing OEAL electrical stepping and source-bound components.
Independent command, plant and trace checks do not establish the authors' hidden
state, complete parameters, reported bench performance or physical hardware
behavior. Current-loop experiments and a survey mechanism test are not
interchangeable. Keep every failure and distinct operating condition.

## Fixed-cohort A/B experiments

Run from the repository root with a fresh output directory:

```sh
PYTHONPATH=src:. python -m benchmarks.ab_native outputs/paper-ab
PYTHONPATH=src:. python -m benchmarks.ab_verify outputs/paper-ab
PYTHONPATH=src:. python -m unittest discover -s tests -p test_ab_native.py -v
```

The verified second candidate used 111 CSV files (including one generated CLI
trace), preserved all 102 files from its first pass, and bound 50 source files.
An independent numerical comparison matched all 111 CSVs from the original
candidate. The combined CLI/profile addition changes two traced dependency
hashes, and an actual combined replay again matched all 111 CSVs. The
verifier admits only the two explicitly reviewed source-inventory hashes,
not arbitrary descendant code. Historical evidence remains tied to its
original base and source hashes. The root verifies DOI, source inventory, raw trace dimensions,
timestamped slots, bounds and content-addressed ledgers using the existing
pipeline. Output is local and includes `index.html`; no paper originals or run
artifacts are placed in the repository.

| Paper | Scoped result | Unresolved |
| --- | --- | --- |
| Fang | 1200-tick positive/negative steps; finite PI cutoff 196.97 Hz, no MFCC −3 dB crossing through 5 kHz | Common-bandwidth comparison and original conditions |
| Yuan | Rotating PIN clip/state experiment; approximately 49.75 V internal storage difference with nearly identical current | Author state, frame and anti-windup implementation |
| Hu | Source-grounded conditional AR, previous-command epochs and shared-integrator saturation; native/analytic comparison | Original Fig.12–15 conditions, flux and gain/angle convention |
| Wang 2DOF | 12 of 20 conditions complete; 48 V equilibrium infeasible in the fixture | Same-domain original experiment and anti-windup |
| Lan | Eight pulse and ten PI conditions, ideal/quantized/causal-FIR estimates | Actual ADC, filter, and table comparison |
| Huo | One ADC cohort; half-carrier current difference 0.199003325 A despite essentially identical period boundary; missing-slot negatives | Source motor/PI/inc gain and reported bandwidth |
| Jiang | 16 conditional native electrical loops, independent matrix-exponential reference | Original delay and bus constraints |
| Dong | Equal-q fixed-pair dwell and 2×2 matched comparison, 630 vs 279 slope calls with identical actions when only caching changes | Original firmware and timing; allowing equal q did not improve the stated matched closed-loop fixture |

The public Hu accepted manuscript is [available here](https://ira.lib.polyu.edu.hk/bitstream/10397/116302/1/Hu_Digital_Current_Control.pdf).
The AR result is a conditional interpretation, not original-figure replication.
A failed limited case, an unreachable operating point or a different objective
cannot be silently recast as successful scientific reproduction.

## Discovery, Hinkkanen and Xiang

```sh
oeal paper-discover --offline examples/paper/hu-discovery.json examples/paper/motor-control-discovery.json examples/paper/drive-control-discovery.json examples/paper/drive-observers-discovery.json --output outputs/discovery.json
PYTHONPATH=src:. python -m benchmarks.paper_inventory --output outputs/paper-inventory
PYTHONPATH=src:. python -m benchmarks.reproduce_hinkkanen outputs/hinkkanen-d4 --design 4 --queue outputs/discovery.json
PYTHONPATH=src:. python -m benchmarks.hinkkanen_stability outputs/hinkkanen-stability
PYTHONPATH=src:. python -m benchmarks.reproduce_hinkkanen outputs/hinkkanen-d2 --design 2 --queue outputs/discovery.json
PYTHONPATH=src:. python -m benchmarks.xiang_dft outputs/xiang-dft
```

Design 2 and Xiang are expected to return nonzero for the recorded appendix and
Table 2 discrepancies, respectively. A successful Design 4 bounded recurrence
does not admit a production controller. Its appendix tolerance is diagnostic,
selected after initial inspection, and one value is outside displayed rounding.
Xiang's synthetic DFT recovers a known R/L fixture; it does not identify the
author's FFNN or sensorless closed loop. The new pipeline's 53 CSVs matched
independent replay on a different Python/NumPy/SciPy patch environment; queue
bytes and exact DOI-set/evidence-reference checks matched, while environment
and derived ledger IDs are separately recorded. Live Crossref attempts failed.
Offline provenance does not prove full-text access or rights.

The C/D, E and F threads continue separately; this commit does not declare
their new experimental results integrated. New bibliographic leads never
replace the existing 24-paper coverage or a scientific acceptance gate.
