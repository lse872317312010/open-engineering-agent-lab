# Source-scoped reciprocity: measured TNN data baseline

This complements, rather than replaces, `benchmarks/f_tnn_real_data.py`.
Kirchgässner et al., [Thermal neural networks](https://doi.org/10.1016/j.engappai.2022.105537).
The authors' [dataset DOI](https://doi.org/10.34740/KAGGLE/DSV/2161054) and
[MathWorks exact redistribution](https://ssd.mathworks.com/supportfiles/EMTDS/data/raw/ElectricMotorTemperatureDataSet.zip)
provide the original measured CSV, not trained model weights. The verified ZIP
(121,358,960 bytes) has SHA-256
`2553ea4d196d3ada62ec0e0492ed30bf949a07691296c50eacd01da167864435`.
Its included LICENSE.txt explicitly says CC BY-SA 4.0 and attributes Wilhelm
Kirchgässner, Oliver Wallscheid and Joachim Böcker (2021). It requests citing
their TPEL article [10.1109/TPEL.2020.3045596](https://doi.org/10.1109/TPEL.2020.3045596).
The 300,061,411-byte CSV has SHA-256
`78f3d150f0f2ad9c5dc7ff24dd12c00d386ad530f48c1589ad24fcd88867d3ad`,
identical to the previously reviewed source. Do not commit raw data or generated
source-derived traces. The author code repo was inspected but no pretrained
model checkpoint was found; no author code executed.

## Why a separate test?

A positive directed thermal-rate matrix need not be a reciprocal lumped
thermal network. Positive capacity C_i and a common symmetric conductance
G_ij require C_i A_ij = C_j A_ji. In particular, an edge with just one
positive directed rate and its reciprocal zero cannot satisfy this identity
with both capacities finite and strictly positive. This is an audit of the
independently fitted baseline, not a finding of error in the authors' TNN.

Fit the same 60 s integrated rate targets, the same 65 training profiles and
training-only feature scales. Exclude validation 4 and test 60,62,74 before
fitting. Independent positive row rates remain the reference, while the
comparison has six symmetric nonnegative G_ij and relative C_PM=1,
other C in [0.01,100], with positive boundary and heat proxy rates. A
second [0.1,10] capacity range is a training-only sensitivity, not selected
by test metrics. The least-squares residual compressed with QR is checked
against the full objective. Bounds are engineering sensitivity constraints,
not measured capacities. No actual loss watts or material/geometry are
known, so absolute C, G, SI-calibrated heat loss and parameter uniqueness
are not established. A fit at a bound is explicitly retained, not called
an identified capacity.

Use the existing reference exact held-input matrix exponential and independent
40-term matrix series; for all holdout profiles, only the initial measured
temperature is used. No teacher forcing. Profile-relative 0.5 s time and
left-hold are benchmark assumptions, not measured timing. Archive the
native OEAL study streams and content-addressed evidence. No online control
or full-paper/hardware claim.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.tnn_reciprocal_rates \
  outputs/tnn-reciprocity --dataset /local/data/measures_v2.csv
PYTHONPATH=src:. python -m unittest discover -s tests -p test_tnn_reciprocal_rates.py -v
```
