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

Run from the repository root with a fresh output directory. The complete A/B
research replay requires SciPy for its independent numerical reference;
use the existing research requirements (see `benchmarks/p6-requirements.txt`).
The eight A/B regression tests and evidence verifier do not require SciPy:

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

The hosted base CI and ARM regression initially failed during collection because
`ab_native` eagerly imported SciPy, which is not a base dependency. The research
imports are now deferred to execution. All eight A/B regression tests run with
SciPy absent; the complete SciPy-backed replay and verifier also pass. Compared
with the previous run, 95 of 111 CSVs match exactly and the 16 Jiang CSVs differ
only at floating-point roundoff (maximum voltage difference 1.14e-13 V, maximum
current difference 1.78e-14 A); layouts and discrete decisions are unchanged.
Both original ledgers remain distinct.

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

## Independently replayed R3 additions

All eight A/B papers now have a third bounded native evidence pass. Source-level
and numeric confirmation do not change their scientific-admission states.
The root replay on the combined discovery source rechecked 158 CSVs and eight
ledgers: 142 CSVs match the delivered run exactly; 16 Jiang traces differ only
at floating-point roundoff (maximum issued/held voltage difference 4.27e-13 V,
current difference 4.98e-14 A). All 22 A/B regression tests pass without SciPy
and with SciPy installed. See [AB R3](ab3-replay.md) for figure and protocol
details, the independent references and all negative tests.

## Track F native replay

The four F studies now use the reviewed descendant preflight documented in
[Track F checkout](track-f-checkout.md). The root reconstructed the exact public
main tree and verified the actual reviewed ancestor and all protected source and
fixture bytes, including the three added modules and two dispatcher changes.
The entire fresh F replay and its verifier pass on these actual sources:
54 CSV layouts match, 45 files are byte-identical to the earlier replay, and
nine differ only at floating-point roundoff (maximum absolute numeric difference
1.70e-12). All 14 checkout regression tests pass. Lean receipts from the
historical child run are preserved; this root replay did not run Lean.

Separate, independently rerun supplemental synthetic experiments remain in the
delivered F merge-fix ZIP, not part of the frozen adapter: Yan's constitutive
Hessian check (frozen-parameter derivative error up to 1391.7 A/s); Wróbel's
sample-delay infeasibility at tick 21; and the shared thermal identification
holdout (measured initialization ~0.731 K, blind initialization ~25.936 K).
Five CSVs were reproduced, three byte-identical and two with roundoff below
1.11e-12. These are not author-supplied datasets, trained weights, or hardware
acceptance.

## E group coupled-loop study and reusable supplement

The E additive workbench now connects four mechanical/electrical papers to the
existing native OEAL plant with actual current and voltage limits. The verified
archive contains 45 conditions (Zhang 12, Liu 9, Wang 9, Kahsay 15), 54 CSVs
and 15 inner-loop NPZs. A separate crosscheck archive contains 168 CSVs.
Independent archive readback checks all 507 listed files and 45 case metric
sets, including time grids and comparator pairing. The root ran 30 scoped native
tests, not the complete historical 34.8-million-tick switching experiment or
Lean. Preserved failure outcomes include current/voltage saturation, infeasible
overload, observer guard and bias. No claim of the authors' exact hardware.

Use [the E workbench](../benchmarks/track_e/swarm/README.md) and its checked
producer receipt from the actual checkout. The exact two-file D2 source overlay
is reviewed atomically; arbitrary changed native code or fixture bytes remain
blocked. Old archived report indexes remain separately attributable.

The [E crosschecks](../experiments/track_e_crosschecks/README.md) use the same
checkout guard. Run `python -m experiments.track_e_crosschecks smoke --paper zhang`
from the repository root. The [DOI index](../experiments/track_e_crosschecks/archive.json)
keeps the historical synthetic outcomes separate from the four short numerical
checks. Optional local ZIP inputs enable CSV prefix and Lean receipt comparisons.
Historical verification uses an isolated local checkout at the original evidence base.

The F supplemental five-CSV witness (820 rows) now has a reusable sibling
[entrypoint](../experiments/track_f_supplement/README.md) and per-DOI original
ledger/projection. No large outputs or original paper data are checked in.
The frozen historical adapter is unchanged; the four supplemental experiments
remain synthetic and scientifically not evaluated.

## Design 2 follow-up (additional literature candidate)

The [Hinkkanen follow-up](reproduce-hinkkanen.md) is outside the fixed 24. It
uses nine native feedback cases (2,889 samples) under engineering voltage
limits, preserving the single expected Appendix B comparison failure. The
inconsistent angle requirements remain 36.584 degrees or below versus
71.948 degrees or above under the stated source equation assumptions.
All ten metadata-source selection negatives and five archive tampering cases
were rejected. The operator-selected metadata and prior-manifest match do not
establish publication identity, reuse permission or scientific acceptance.

This integration does not remove the previous A/B exact source inventory pins.
The new CLI changes its inventory to a third exact reviewed value; previously
frozen evidence is kept under its original source identity. On the exact
combined candidate tree, independently regenerated A/B R2 and R3 retain all
111 and 158 CSVs, respectively; 95 and 142 are byte-identical to the corresponding
original releases, with only 16 Jiang traces in each differing by floating-point
roundoff (maximum numeric differences 1.14e-13 and 4.27e-13). Both verifiers and
all 22 A/B regression tests pass. The native E guard passes on the combined tree
(9 guard tests, 7 projection tests, 5 Kahsay tests); the F sibling generates and
verifies all four ledgers, with five CSV files byte-identical to the prior root
replay. This does not rerun the complete historical E, F or hardware assets.

## C/D bounded native evidence and independent whole-cohort audit

The [C/D entrypoints](paper-cd-native.md) now add seven independently scoped
numerical studies and a separate refusal/plant-only preflight for Sun. The
root verified all 1,338 archive file hashes, re-executed 125 frozen algorithm
replays (159,751 input rows), audited 797,612 signal rows including the separate
8,000-row Sun preflight, and performed independent physical and algebraic
diagnostics. All eight experiment commands were separately rerun on the
current native source. The 441 CSV layouts matched; 287 files were byte-identical,
and other differences outside the synthetic Xiang network were below 4.15e-9
in their respective numerical columns. All scoped check flags and non-admission
states matched.

Xiang's training is separately environment-sensitive: the same seed and NumPy
version produced a root-repeatable but different synthetic weight vector (max
weight difference 7.72e-4), with at most 9.69e-6 V difference on the common
0–5 A prediction grid. Holdout peak residuals were 7.477 mV versus 7.479 mV,
and some observer traces differed by up to 0.00760 in mixed column units.
The original frozen-model replay and the new root training remain distinct.
Neither set is the author's network; all original failures persist. A new
weight-frozen replay entrypoint is a separate pending improvement.

The latest independent 24-DOI audit is an external evidence artifact, not a
replacement implementation for the already integrated groups. Its 448 streams
(421,072 stored rows, 421 unique CSV hashes), 4,198 per-stream checks and 125
local predicates were retained. The root independently re-ran its archived
signal-boundary checks, not the entire historical tens-of-millions-of-ticks
simulation. The targeted Hu public-benchmark endpoint repair is now integrated as a
separate reviewed change, not by merging the larger independent audit patch.
The historical divide-by-zero witness is retained.

E crosschecks' new short entrypoints were also rerun on actual 7647515: 10
targeted tests passed, and all nine CSV prefixes (8,516 rows) matched the
delivered checksums exactly. The optional SciPy-free base tests completed
with a dependency skip; this root did not run Lean.

All fixed 24 papers have been addressed; 22 controller/model studies have
scoped actual native evidence, Zhu has representative survey-algorithm
evidence, and Sun remains source-blocked with zero paper-specific algorithm
runs. None has achieved full scientific acceptance or independent hardware
validation. New bibliographic leads never replace the fixed cohort or a
scientific acceptance gate.


## A/B R4 and Hu public-benchmark full-delay repair

The [R4 experiments](ab4-replay.md) add 136 conditional native electrical
closed-loop runs across five papers and source checks on the other three.
The original release's 189 CSVs and all eight ledgers passed independent
readback and ten tamper negatives. A fresh combined-source R4 run retains all
189 CSV layouts, with 153 byte-identical and 36 differing only at floating-point
roundoff (maximum absolute numerical difference 2.71e-13). The 21 new regression
tests pass. No scientific admission state, constraint failure or author metric
was changed.

The [Hu public-benchmark repair](reproduce-hu-fscd.md) corrects our own full-delay
inactive-port division by zero and distinguishes frequency-domain mode labels
from actual command modes. It does not resolve the article's remaining
normalization or original experimental disagreements. Independent review reran
18 endpoint cases with 6,720 applied-voltage slots: dual command responds in
two samples, single command in three; independent current error is bounded by
8.55e-9 A in the tested domain. All 47 selected previous traces were byte-identical
before and after the repair; 42 also match their earlier released hashes.
The review executed 26 scoped tests; the older focused Hu and round-two tests
also passed on the combined current source. A fourth exact approved source
inventory is added to the A/B verifiers, leaving all historical identities intact.

The E source mirror remains pinned to its original 41 source inputs. Hosted
CI found nested Ruff caches made an otherwise unchanged source tree appear to
have 51 files. The verified corrective entrypoint ignores only the known
generated cache entries under the three archived nested configurations and
retains rejection of linked, unexpected or fabricated source files. The
original hashes, external ZIPs, models, numerical thresholds and evidence remain
unchanged. The child reproduced the full CI ordering on Python 3.10, 3.11 and
3.12, including real Ruff 0.17.8 cache generation; the root checked the original
seal and cache-format negative controls locally. This is a tooling-only repair.
