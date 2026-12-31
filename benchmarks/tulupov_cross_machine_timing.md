# Tulupov v2 exact cross-machine and embedded timing comparison

Exact preprint DOI [10.5281/zenodo.22767461](https://zenodo.org/records/22767461)
v1.0, 15 September 2026, and software DOI
[10.5281/zenodo.21826940](https://zenodo.org/records/21826940) v2.0.0,
6 August 2026, both CC BY 4.0, Nikolay D. Tulupov, Dmitrii A. Kanurin,
Sergey K. Makov, Alexander M. Tishin. Zenodo records mutually identify
the supplement and paper, and the software record identifies GitHub
v2.0.0 as identical. Published MD5 and independently obtained exact SHA-256
are pinned. Source ZIP has 39 entries including directories and cached
bytecode; commit comment 59e53edd4c3102828595c097e12d7b1a581f3346.
Manifest includes every file byte length/SHA-256/Git blob SHA-1, with all
seven old source pins matching. Nothing extracted or executed from author
code/notebook; numeric XLSX sheets read without executing formulas/macros.
No prior four-CSV model replay or raw source redistribution.

Preprint Table 5 page 13: exact code anchor src/cross_machine.py and data
dictionary define explicit RMSCurrent/PhaseAdvance mapping (no sqrt2),
nearest fixed current grids within 8 A, q=0 excluded, deterministic
per-slice 15% test membership seed42 for four Motor-CAD maps. MathWorks
data use documented positive motoring filter and 5/40 A bins with
minimum group counts, 80/20 row split seed42 and train-only aggregation.
Centered OLS then normalized QR identifies five coefficients separately
per machine; no direct coefficient transfer or held-out retuning.
Table5 counts, R², RMSE, MAE, MaxAE reproduce all 30 rounded printed
values, test-only torque-span NRMSE does not match any of five.
Using full retained dataset span instead matches Gen1.1, Gen2, e2, e10
to printed three decimal percent. MathWorks full retained 0.697075%
versus paper 0.696%; full raw workbook 0.693106%, test span 0.697441%.
Keep all definitions; no proof of author error. Motor-CAD maps are
simulated shaft torques, MathWorks reference values are processed
source data described as measured in the preprint, not independently
acquired evidence or new hardware.

Table6 page14: new fit of all 383 retained Gen1.1 regular 1000rpm map
points; no correction at independent source 50 off-grid 1000rpm, 29
exact current commands present at all three 1000/3000/6000rpm speeds.
The 6000rpm blank torque row is retained as one nonconverged exclusion.
All 25 table numbers round as printed. Shaft torque change −0.362733 and
−0.903913 Nm mean and maximum absolute 0.482631/1.202884 Nm.
Paper narrative residual uses Motor-CAD minus model (+0.509 at 1000rpm,
−0.395 at 6000rpm); report metric prediction minus reference has reversed
sign. Wrong sqrt2 current hypothesis, applied to frozen coefficients,
raises independent 50-point off-grid RMSE from 1.42546 to 79.96697 Nm,
not a competing fitted model. No assumption of continuous speed,
temperature, current hull or other-machine operating-domain admission.
OEAL existing compiler evaluates exact recorded source points, 937 static
arithmetic evaluations including in-sample and repeated matched 1000rpm
points, not 937 distinct records or native dynamic simulation. Maximum
compiled-vs-independent expression parity 0 Nm.

Preprint Table8 p17, Eq16 p16: original 10 distinct call-count rows
(100..1000) for each of five C routines on source AT32F403A/407 240MHz.
Independent centered slope vs polyfit parity <=8.89e-16 us/call.
All 15 rounded table fields match. COTM .557426964us, quadratic .673760321us,
cubic .747650127us, constant dq .369343794us, bilinear LUT 2.574847152us,
LUT/COTM ratio 4.619165. LUT fitted intercept −15.928653us is regression
extrapolation, not physical negative overhead. Adjacent increments and
final total/N separate; no repeated same-N timing records, no tail latency,
WCET, fresh silicon run, compiler/firmware binary or target hardware
verification. Slope includes incremental loop/call overhead.

Trusted checkout/interpreter, nonconcurrent private source/output.
Normal actual source test and verify-only byte replay pass. Minimal
source test skips if optional openpyxl unavailable.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.tulupov_cross_machine_timing \
  --source-root /private/tulupov --out /private/fresh.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.tulupov_cross_machine_timing \
  --source-root /private/tulupov --out /private/fresh.json --verify-only
OEAL_TULUPOV_CROSS_SOURCE=/private/tulupov PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_tulupov_cross_machine_timing.py
```
