# Liu measured-data train-only reciprocal three-node holdout

Existing DOI [10.1109/TPEL.2024.3409388](https://doi.org/10.1109/TPEL.2024.3409388).
Exact author [software repository](https://github.com/Zirui24/lptn_informed_LSTM)
commit 98e4566b5fb7c70499996fda18dd73179ec16509; MIT software, separately licensed
data terms not verified, operator-local raw analysis only. Exact 20 Git files and
previous reviewed LPTN result are pinned by existing source checker; original
VOR and LSTM weights unavailable. No notebook execution or raw redistribution.
Original source fixed LPTN, source scaling and duplicate-d audit remain intact.

Before fitting, fix the source notebook's declared 13 training profiles
(0–5,7–13), heldout 6/15 and excluded 14. Read all source bytes for identity,
but only parse actual train measurement records into fitting features.
Each nonoverlapping 60 transitions uses measured beginning-state temperatures
and next-row exogenous inputs, matching the source notebook Euler epoch.
The 1s sample is a notebook assumption, no acquisition timestamps recovered.
Use fixed original three capacities, and seven positive [.25,4] multipliers
for four source conductance terms and three heating terms; enforce identical
multiplier on both directions of each reciprocal internal link. Fit combined
unweighted measured-state temperature increments through constrained linear
least squares on training windows only. Exclude incomplete trailing windows,
retain their counts. Freeze coefficients before loading heldout numeric profiles.
No heldout tuning, no model selection, no capacity fitting.

Complete heldout rollouts use only each measured initial state and externally
recorded current reference magnitude, speed, coolant outlet and ambient inputs.
Every interval uses native typed OEAL scalar compiler and independent vectorized
heat-link reference; reciprocal energy closure checked. Temperature differences
are numeric dimensionless at scalar compiler boundary (heat W, capacities J).
Guard nonfinite or outside [-50,300]°C numerical domain; no hardware extrapolation.
Compare the old fixed source model (must recover prior reviewed RMSE), frozen
fitted model and frozen fitted model using counterfactual duplicated d current
magnitude; never fit the negative branch. The measured-state window score and
autonomous rollout use different information; neither is original LSTM
prediction or independent experiment.

## Reviewed actual result

81,149 train rows; 1,348 complete windows, 256 trailing intervals omitted
from fitting. 8,347 rows in two heldout groups, 8,345 transitions per branch;
excluded profile14 has 8,229 rows. Training matrix rank7 condition428.29;
rotor-ambient multiplier hits upper bound4, so these rates are not evidence
of identifiable physical parameters. Other magnitudes 0.482/0.582/0.751,
0.559/0.326/1.068 for GW/GC/GSR and three source heating terms.
Training increment RMS 1.9587→0.7157°C. Heldout window RMS improves on both
id6 (1.2345→.7012°C) and id15 (2.3987→1.0653°C).

Full rollouts **do not** consistently improve: profile6 winding/stator/rotor
RMSE [1.316,.842,.769]→[2.601,1.765,.972]°C, all worsen; profile15
[3.066,3.478,3.222]→[2.421,1.534,2.527]°C all improve.
Frozen duplicate-d negative gives [4.942,3.110,2.351] and
[8.204,4.640,5.202]°C; profile15 winding maximum14.160°C.
25,035 native steps across all three branches, maximum native/vector
difference3.59e−15°C and reciprocal/external energy residual≤9.1e−13 W.
The locally fitted source topology is not established as a better global
predictor, or as original authors' physical coefficients. No model
selection based on these two test profiles, no WCET/hardware/scientific claim.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.liu_lptn_holdout /local/source /local/prior.json --out /local/new.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.liu_lptn_holdout /local/source /local/prior.json --out /local/new.json --verify-only
OEAL_LIU_LPTN_ROOT=/local/source OEAL_LIU_LPTN_PRIOR=/local/prior.json PYTHONPATH=src:. python -m unittest discover -s tests -p test_liu_lptn_holdout.py
```

Reviewed result SHA `9cc752e893d92c52a86cddf940f2a4921ecf499dade48b13940e807449f6b9fc`.
Exact replay uses the same numerical runtime. Portable semantic tests avoid
requirement for identical BLAS-generated fit bytes; true-minimal runtime
explicitly skips only SciPy-dependent fit and checks source/compilation.
