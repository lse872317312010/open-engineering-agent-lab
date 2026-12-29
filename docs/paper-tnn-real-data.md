# Independent four-temperature real-data baseline

The exact public electric motor temperature dataset, DOI
[10.34740/KAGGLE/DSV/2161054](https://doi.org/10.34740/KAGGLE/DSV/2161054), is
available from the author's dataset listing and the corresponding MathWorks
[download](https://ssd.mathworks.com/supportfiles/EMTDS/data/raw/ElectricMotorTemperatureDataSet.zip).
Use the extracted `measures_v2.csv`; no data or author weights are distributed
with OEAL. Dataset attribution under CC BY-SA 4.0 applies to derived reference
records. The independent benchmark does not reproduce the author TNN paper
(10.1016/j.engappai.2022.105537) or OLTEM, nor does it establish an SI-calibrated
reciprocal thermal network.

Problem: obtain a reliable independent performance baseline on true measurements,
without profile leakage or teacher forcing. The four measured temperatures
are PM, stator yoke, tooth and winding. The existing six-node research thermal
geometry is not silently substituted; use positive rates between measured
nodes, ambient/coolant boundaries, and nonnegative loss proxies (not measured
heat). Fit 60-second integrated training windows with SciPy NNLS; scale proxies
using training profiles only. Exact ZOH and independent matrix-series replay
use the same frozen coefficients. Reuse the existing OEAL study streams and
content-addressed evidence ledger. No new general solver or data acquisition
service. Python 3.10-compatible NumPy parser; SciPy is an optional research
dependency, not part of base CI.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.f_tnn_real_data \
  outputs/tnn-real --dataset /local/data/measures_v2.csv
PYTHONPATH=src:. python -m unittest discover -s tests -p test_f_tnn_real_data.py -v
```

Source SHA-256 is checked before parsing. Exact 1,330,816 rows, 13 columns, 69
contiguous groups. Train 65 groups totaling 1,233,488 rows; validation 4;
test 60/62/74. Validation and test excluded prior to feature scale and fit.
A measured initial temperature vector is required; subsequent replay never
reads measured targets. No explicit acquisition timestamp is available, so use
0.5-second profile-relative labels. Source data must not be copied to main.

Test sample-weighted RMSE (PM/yoke/tooth/winding): 4.607/1.324/1.981/2.514 C,
vs initial-state persistence 23.976/22.291/25.975/32.042 C. Full held-out
trajectories and metrics are generated locally. This establishes a scope-specific
independent baseline only. No author metric or hardware acceptance.
