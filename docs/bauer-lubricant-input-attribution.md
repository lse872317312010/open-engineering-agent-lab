# Bauer two measured heat-up logs: initial and input attribution

Existing DOI 10.1109/IECON58223.2025.11221072 and
[author text arXiv:2610.23881v1](https://arxiv.org/html/2610.23881v1),
not exact conference VOR bytes. Source model and observer constants
are the existing frozen code. DaRUS 10.18419/DARUS-5015 v1.0 CC BY4.0,
Christian J. E. Bauer and Markus Neher (2025). The private source backup
ZIP 54,423,318 B SHA
961f22a78d30058f9d30b98b89320833f680d818be81b5aeaaeb1221a4e94497
contains the original validated files and registry. Only two heat-up
CSV members and the registry are decoded in this gate, not the other
validation recordings or separate direction data. Source metadata
registry SHA5f0dc8b0e3b678301dc86d1360b8956921ed86b9f2f8010197c32d6ec101ef71;
ID381729 5,413,972B SHA99b2e1b1d1f74eef3afa19c7c87fe2a6cd28a94dc1774628cad45c4f5c1d3f46,
ID381730 5,338,470B SHA2189fc93bbdfabcd97b47050d0695bd21de07e87ad48d0380fbfdd061911d35e,
official MD5 and original member identity checked. No newly downloaded
public datasets or raw redistribution.

Both logs use 86,401 actual rows, 86,400 intervals at 25ms (2,160s each).
Use measured absolute friction torque×speed left hold; prior fixture rejects
negative products. No new friction-law fit. Native RK4 affine matrices
from the existing validation and independent exact-ZOH maps are retained.
Set the arithmetic reference to initial measured ambient C, not absolute
0°C. Decompose *relative temperature* by linear superposition:
initial homogeneous state + measured heat input + ambient variation +
(for Luenberger only) measured housing variation under its fixed gain.
Each contribution is a computed K increment relative to the chosen
reference, not a separate measured physical heat pathway. The initial,
ambient and housing contributions depend on reference choice; full
absolute prediction and removing solely heat input are the intended
contrast. The observer may produce a negative ambient contribution
because feedback holds measured housing as a separate input.

Recombine the components, then omit only measured heat power while
keeping *the same* measured ambient/housing and initial state, a
conditional no-heat-input counterfactual for the algorithm, not a
physically realizable no-power experiment. The prior eight-file replay
has zero-input comparison only for cooldown; here we do not rerun all eight
or the earlier −10K initial offset branches. Each of two records has 3
open-model and 4 Luenberger component advances, 1,209,600 native-equivalent
affine increments total, 691,200 independent all/omit exact-ZOH increments.
128 direct native actual-state/left-hold probes, plus separate each-component
exact-ZOH recurrence checks at 16 anchors and homogeneous endpoint from
matrix power. No claim of direct RK4 at every increment.

At 2160s, ID381729 open-model contributions initial −.575797K, ambient
+.034999K, heat +8.185328K (lubricant); observer initial effectively zero,
ambient −.126056K, heat +.131917K, housing +6.593852K. ID381730 open-model
initial −.324502K, ambient +.169016K, heat +20.346155K; observer initial
effectively zero, ambient −.406553K, heat +.335724K, housing +18.179730K.
Actual lubricant MAE (full vs heat omitted) .582783→5.413267K,
.766136→13.112113K open model; 1.141102→1.694332K and
1.548249→2.793179K observer. The housing channel strongly masks removal
of the heat input within this conditional fixed observer. It is a measured
temperature input, not independent prediction of housing and not a
sensorless estimate. The reduced sensitivity is not evidence for an
accurate friction law, admissible missing physical power, or successful
original Table II reproduction. Preserve the prior source Table II
implementation, weighting and Kalman uncertainties; no model refit,
source-fitted friction coefficients, independent hardware or full-paper
claim.

```sh
PYTHONPATH=src:. python -m benchmarks.bauer_lubricant_input_attribution \
 --archive /private/reviewed-backup.zip --output /private/fresh.json
# same arguments + --verify-only
OEAL_BAUER_INPUT_ARCHIVE=/private/reviewed-backup.zip PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_bauer_lubricant_input_attribution.py
```

Optional SciPy modal acceleration, source-free negatives in minimal.
