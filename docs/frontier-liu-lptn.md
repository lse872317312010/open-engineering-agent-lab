# Liu 2024 actual IPMSM LPTN data and author notebook audit

Zirui Liu, Wubin Kong, Xinggang Fan, Zimin Li, Kai Peng, Ronghai Qu,
*Hybrid Thermal Modeling With LPTN-Informed Neural Network for Multinode
Temperature Estimation in PMSM*, IEEE TPEL 39(9), 10897–10909 (2024),
[DOI](https://doi.org/10.1109/TPEL.2024.3409388). Published paper identity
and IEEE DataPort relationship verified; exact VOR full-text bytes not
obtained. Author [MIT software repository](https://github.com/Zirui24/lptn_informed_LSTM)
commit 98e4566b5fb7c70499996fda18dd73179ec16509 has original 16 CSV profiles,
saved `temperature.csv`, source notebook and labels. All 20 exact Git files
bound by Git blob and independent SHA-256. Dataset is author-public; no
separate data license verification and no raw data redistribution. Code
static inspection only; no notebook execution, untrusted models or
retraining. Optional MATLAB adapter remains paused.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_liu_lptn /absolute/source
OEAL_LIU_LPTN_ROOT=/absolute/source PYTHONPATH=src:. python -m unittest discover -s tests -p test_frontier_liu_lptn.py
```

Local files use basenames defined in PINS; exact source path, length, SHA
and Git blob in that mapping. Source README reports 23.8 h; actual 16
records total 97,725 rows, which would be 27.15 h at notebook's 1s stepping
assumption. Original acquisition timestamp field absent, so neither row
duration nor 23.8 h represents independently measured file clock. Do not
claim differing authors' original experiments.

## Source three-node thermal replay

Static notebook cell 4 has capacity (3716.15, 5616.32, 5329.69 J/K),
winding-stator G=1/.01375 and stator-coolant G=1/.01879 W/K; rotor links
variable from normalized speed with exact printed numerical coefficient.
Reproduce source reference current magnitude `hypot(IdRef,IqRef)`, source
Euler 1s and source measured initial temperatures; source uses row k inputs
for its preceding→current sample. No independent epoch confirmation.
Independent reciprocal heat-link scalar expression versus saved author matrix
output across all 16 profiles (97,725 rows in total) maximum temperature difference below
3e−14 °C, heat balance maximum <1e−12 W. 1,284 actual OEAL compiler probes
max difference 0 °C. Compiler supports SI electrical-energy dimensions,
temperature numeric differences at boundary are dimensionless (K implicit);
physical graph heat balance checked independently. No generic thermal
solver replacement. Original source stored outputs verified against all
raw profile columns.

Source notebook explicitly excludes id14 and holds out id6/id15 from its
LSTM fit. These are preexisting source model estimates, not retraining
or claim that physical component parameters were fit solely on remaining
profiles. For source id6 (3779 rows) three-node RMSE winding/stator/rotor
1.3162/.8422/.7692 °C; id15 (4568 rows) 3.0664/3.4776/3.2223 °C.
Reference current vs measured feedback differs relatively little in
these examples; alternative raw-speed exponential (rather than double
normalization) alters id15 rotor RMSE to 1.7149 °C; this is independent
sensitivity, not a correction to source paper. Wrong duplicated d current
in thermal core is a counterfactual negative test: maximum trajectory
difference 3.6324 /15.0037 °C for id6/id15. Actual notebook thermal core
does **not** use the duplicated d expression.

## LSTM preprocessing and residual skip coordinates

Source notebook cell 7 has duplicate d-axis feature `sqrt(IdRef²+IdRef²)`
instead of dq magnitude, while cell 4 uses correct dq. Across actual
97,725 source records the difference RMS 49.0734 A / max 311.76 A;
7 samples meet |d|<1A, |q|>20A, while duplicate-d feature underrepresents q.
This verifies released static code behavior, not that the published results
used this exact notebook or that replacing the feature will improve a
trained model.

Cell 8's declared split train all except 6/15/14. Cell 9 computes global
min/max over all profiles including test targets and excluded14 rather than
training-only. Nine of 18 scaler columns differ from train-only extrema;
two are affected by held-out test readings (rotor estimate:40 points,
rotor target:22 points outside train range), seven by excluded14. Distinguish
test vs intentionally excluded profile effects; do not assert leakage
caused the original paper result. This is a released public notebook
preprocessing defect under strict untouched evaluation.

Cell 10 adds normalized LPTN estimates into independently normalized target
coordinates as skip terms. In source's global scaling, zero residual
would not simply recover physical LPTN temperature: inverse mapping gain
rotor .778129, winding .679219, stator .645974, offsets 4.13038/5.62994/6.99813
°C. On declared heldout ids6/15, this conditional zero-residual mismatch
has RMS 4.6862/6.0815/4.6919 °C and maximum 7.4565/12.1160/8.9194 °C.
A trained residual can in principle compensate; these are not recovered
network prediction errors. No original weights or complete LSTM reproduction.
No original closed-loop/hardware acceptance; source temperature measurements
are author-provided, not independent hardware.
