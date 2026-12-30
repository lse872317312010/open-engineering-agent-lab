# Bauer all eight exact measured lubricant observer validation logs

Existing [DOI10.1109/IECON58223.2025.11221072](https://doi.org/10.1109/IECON58223.2025.11221072)
and [author arXiv v1 text](https://arxiv.org/html/2610.23881v1), Table I/II,
not verified conference VOR bytes. Author [DaRUS-5015](https://doi.org/10.18419/DARUS-5015)
version1.0 CC BY4, Christian J. E. Bauer, Markus Neher (2025), actual
8 public validation files: 5 heat-up, 2 long-term, 1 cool-down. Exact
registry capture and original CSV file IDs, bytes, registry MD5 and
independent SHA-256 are pinned in FILES. New downloads original file
format (not tab conversion), retained local only. Existing one-file
direct native replay remains intact; this uses same constants and fixed
source Luenberger observer, no refitting or model tuning.

Actual clock inspection: three heat-up files at2.5ms (864001 rows
each), two at25ms (86401 each), two long-term25ms (576001 each), cooldown
100ms (432001). All 4,348,800 intervals use measured input left hold, no
resampling. Native RK4 affine two-state matrices derived by basis
evaluating existing native RK4 and fixed source RHS at each actual
cadence; apply those exact-equivalent maps to every measured interval
using causal modal scalar filters. Independent exact-ZOH matrices by
Cayley-Hamilton and separate full sequence replay, direct native
actual-state/input and independent recurrence probes at64 anchors
per mode/log. This is native-equivalent affine advancement, **not**
claim that every step called RK4 directly. Four modes (correct and −10K
lubricant initial offset, open model and Luenberger), 17,395,200
native-equivalent intervals plus cooldown zero-power comparator. No raw
trajectory output. Max native vs exact-ZOH ~3.46e-9K and direct actual
native max2.13e-14K. SciPy optional for accelerated modal filtering.

Use actual measured friction torque×speed magnitude instead of original
unknown fitted friction model. All eight measured files have zero
negative products; keep source Eq1 absolute convention, no evidence
that a signed formula is always equivalent under other inputs.
Actual cooldown initial velocity −1.5725rad/s, left-hold energy142.33J
despite source description motor disabled; enable signal absent, no
inference of actual enable/duration, retain fixed zero-power comparator
separately. Cool-down observer MAE .6350K vs model .7193K;
zero-power .6344/.7764K respectively. Other seven files model MAE lower
than observer. Correct-init lubricant MAE sample-weighted model .89566
vs observer1.31626K; equal-file .89642/1.33126K; duration-weighted file
means1.02680/1.16334K. Last weighting is a file-mean weighting, not
exact continuous-time integral. Different sample cadences change pooled
weights. Max abs3.868/3.651K. Printed TableII model.8427/3.4389, observer
1.3073/3.6098 and Kalman1.2956/3.8232 K (MAE/max) remain distinct:
measured friction substitution, weighting, unknown fitted law, omitted KF;
not an exact source TableII reproduction. Wrong initial delta to correct
branch falls below1K near186.90s for observer, model not within heat-up
and ~10145s long/cool; delta is not actual measured-error convergence.
No original full observer/KF reproduction, actual hardware, or scientific
acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.bauer_lubricant_validation \
 --source-root "$OEAL_BAUER_VALIDATION_ROOT" --out result.json
# --verify-only for same numerical environment exact result bytes.
```
