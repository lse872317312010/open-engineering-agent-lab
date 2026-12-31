# Kaufmann/Kozovsky source-only transfer and timing boundary

Exact VOR [10.4230/OASIcs.DX.2024.18](https://doi.org/10.4230/OASIcs.DX.2024.18),
David Kaufmann, Matus Kozovsky, Franz Wotawa, OASIcs DX2024, CC BY4.0,
21 pages. Publisher original PDF exact SHA
7778c631178219937dc28b7239405f73ce90966a4224712985c6ef216ba2a99f.
https://drops.dagstuhl.de/storage/01oasics/oasics-vol125-dx2024/OASIcs.DX.2024.18/OASIcs.DX.2024.18.pdf
No raw data redistribution. Dataset Zenodo10.5281/zenodo.13889418 is CC BY4.0
as previously reviewed but local MAT/metadata and prior output absent on
this run; official API returned HTTP429, stop further requests. No prior
two healthy record transform/RMS sweep, FMU, fault injection or classifier run.

Table4 p18:16 contains 96 displayed accuracies (3 train/test settings,
4 classifiers, 4 class targets, 2 normalization options). Record all
96 values and calculate 32 matched-column paired differences, both
sim→sim−sim→meas and meas→meas−sim→meas, in percentage points.
These are comparisons between reported values, not re-estimation, confidence
interval, or proof of identical samples between settings. No support
counts, fold IDs, record grouping, random seed or split membership available.
Source reports cv5 and30% split; neither verifies independent record/test
partition. Four target schemas have distinct class targets. Normal-inclusive versus
normal-exclusive changes eligible class sets; changing exact-turn labels
to phase labels may use the same rows. Actual denominator/split identity
is unavailable. Do not equate unlike targets or average them.

Sim→meas ranges, all model/scaling choices:
- exact-turn including normal .333–.451; sim same-column drop40.8–61.1 pp,
  measured same-column drop46.4–64.0pp.
- exact-turn excluding normal .416–.505; sim drop41.7–55.1pp,
  measured drop39.8–52.1pp.
- phase including normal .800–.854; sim drop9.8–13.3pp,
  measured drop14.4–19.6pp.
- phase excluding normal .932–.982; sim drop0.2–3.6pp,
  measured drop1.7–6.4pp. RF both scalings .982 here, but phase including
  normal .834/.832. Different label sets, not same denominator improvement.

Algorithm2 p18:17 explicitly trains AE from simulated normal and validates
against measured normal; measured normal reconstruction errors contribute
speed-specific mean plus r*std threshold and cubic fit. Algorithm3 applies
simulation scaler, AE, threshold and RF (phase confidence >60%). Fig7 p18:18
reports100% normal; exact measured normal threshold/calibration vs test
record separation and test-support counts are not documented. Actual
overlap/leakage is unknown; do not assert it occurred or did not occur.
This is a source validation identity limitation, not an empirical classifier
score, fault classification reproduction or source data audit. Original
native dynamic model and independent hardware validation absent.

Separate throughput criterion: §3.4 p18:15 trigger stride100 samples at10kHz
=10ms/100Hz; p18:18 reported AE prediction18ms, RF4ms additionally when
following anomaly branch; source total22ms plus active window. Under
hypothetical single serial non-overlapping computation, ideal capacity
55.56 predictions/s all-normal (18ms) or45.45/s all-anomaly (22ms), utilization
1.8/2.2 respectively. Both >1. Predeclared100 requests at0,10,...,990ms,
hypothetical finish1800/2200ms, last wait792/1188ms, last completion latency
810/1210ms excluding sensor window/other overhead. Closed form and explicit
finite schedule agree. This demonstrates a source reported latency vs
sustained-trigger arithmetic constraint **only**: actual parallelism,
batching, drop/coalescing, hardware latency distribution and scheduler
unknown; no assertion of real measured backlog or deadline miss. No
repetition of prior adaptive 60/120-window calculation.

```sh
PYTHONPATH=src:. python -m benchmarks.kozovsky_validation_scope /private/paper.pdf --output /private/fresh.json
# --verify-only verifies exact existing aggregate.
```
