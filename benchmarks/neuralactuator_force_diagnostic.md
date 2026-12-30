# NeuralActuator author-data independent force-x diagnostic

This is an offline exact-data and scalar OLS check, **not** a reproduction
of NeuralActuator's Transformer, its 3D force/contact gate or motor condition
heads, physical actuator torque or native closed-loop dynamics.

- Paper DOI: https://doi.org/10.15607/RSS.2026.XXII.159 (RSS July 2026).
- Expanded author preprint v1, 2026-07-13: https://arxiv.org/html/2607.11734v1
  (CC BY 4.0); conference PDF binary and model checkpoint unverified.
- Exact MIT author data repository:
  https://github.com/Frank-ZY-Dou/Dynamics-Modeling/tree/d812ba3793e94a65de2315dbd3a845aa09efe082/NeuralActuator
- Dataset mirror: https://huggingface.co/datasets/frankzydou/NAD
- Reference OEAL base: c2fc817dd39ce5b22c29fec9579bede9829a94b9.

From OEAL root with trusted Python and local operator-authorized source root:

```sh
PYTHONPATH=src:. python -m benchmarks.neuralactuator_force_diagnostic \
  --source-root /authorized/local/NeuralActuator --out /existing/parent/newdir
PYTHONPATH=src:. python -m benchmarks.neuralactuator_force_diagnostic \
  --source-root /authorized/local/NeuralActuator --out /existing/parent/newdir --verify-only
```

Exactly five required files: docs/dataset.md, data/force_sensor/force_x_plus/
train/001.csv, train/002.csv, test/001.csv, and
data/force_sensor/force_x_plus_ref/test/001.csv. Exact length, SHA-256 and Git
blob identities are in the module. No author data/code included; no network or
author code execution. Existing dependencies only. Output parent must exist
and target must not. Atomic result.json, trace.csv, receipt.json; verify-only
rerenders and compares bytes and inventory without writing. File hashes do not
attest a malicious interpreter, concurrent mutation or cross-BLAS determinism.

Two author TRAIN trajectories (451+415 rows) fit rank-nine centered/scaled
OLS with intercept, four contemporaneous motor currents normalized by 1 A
(mA / 1000) and four command-minus-position errors normalized by 1 rad. Target
force_x / 1 N is the measured author F/T channel; no future samples. Source
anchor is the author schema, not an author OLS algorithm. The compiler's
nominal 17 ms is stateless convention; timestamps are checked monotonic.

Held-out author +X test: 542 measured samples (range -4.043 to +1.513 N).
Rectangular marginal train support admits 437 and rejects 105; guard also
rejects nonfinite or wrong-shape inputs. Admitted MAE 0.501495 N, RMSE
0.613626 N; all 542 offline including rejected predictions MAE 0.599448 N,
RMSE 0.744381 N, zero baseline MAE 1.797509 N, train-mean baseline 1.216062 N.
The guarded model is only a diagnostic, not a safe force sensor.

Matched contact-free test has 542 sentinel -999 values on all three axes:
no measured labels, not measured zero. No scoring. Predictions offline
mean abs 0.368368 N is not error. Overall 1,950 samples, 1,840 guarded
compiler evaluations and 110 rejections (105+5). Compiler/reference parity
<1.34e-15 N in audited environment. Scientific and hardware acceptance false.

```sh
PYTHONPATH=src:. python -m unittest tests.test_neuralactuator_force_diagnostic -v
OEAL_NEURALACTUATOR_SOURCE_ROOT=/authorized/local/NeuralActuator PYTHONPATH=src:. \
  python -m unittest tests.test_neuralactuator_force_diagnostic -v
```

The optional exact-data test verifies two repeated runs, receipt check,
source tamper rejection, sentinel/holdout status and false acceptance flags.
