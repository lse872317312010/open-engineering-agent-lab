# Franzese et al. MUKCa: Panda3 socket consistency audit

DOI [10.1038/s44172-026-00633-4](https://www.nature.com/articles/s44172-026-00633-4).
The indexed publisher VOR [PDF](https://pmc.ncbi.nlm.nih.gov/articles/PMC13421692/pdf/)
and exact public [author repository](https://github.com/platonics-delft/kinematics_calibration)
commit `58cb04a203d3bd5694677d8e8248ef7240feb343` were reviewed.
VOR bytes not archived. The runner pins 12 exact public source files, including
nominal/calibrated URDFs, six measured encoder logs, recorded KPI, source
reader/optimizer and paper reproducibility instructions. No raw source is included.

Run from the OEAL repository with NumPy, SciPy and PyYAML and an operator-local
checkout of the exact author commit:

```sh
PYTHONPATH=src:. python benchmarks/frontier_franzese_mukca.py \
  --source-root "$SOURCE" --out /tmp/franzese-review.json
PYTHONPATH=src:. python benchmarks/frontier_franzese_mukca.py \
  --source-root "$SOURCE" --out /tmp/franzese-review.json --verify-only
OEAL_FRANZESE_SOURCE="$SOURCE" PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_frontier_franzese_mukca.py
```

The byte replay checks an output on the same environment; regenerated
floating-point aggregate bytes can differ across versions/BLAS. The source
tests use numerical tolerances instead of imposing cross-platform digest equality.

## Scope
Eq14 includes within-socket squared variance, squared mean-distance deviation and
regularization. Eq15 pools Euclidean deviations of each predicted point from its
predicted socket mean. Here only measured joint configurations and published
saved robot models are replayed. OEAL AlgorithmModel composes each rigid
homogeneous transform, with external trigonometric rotation construction,
independent SciPy Rotation reference, and comparison to 60 saved author FK
coordinates. This is not a re-optimization or a dynamic closed-loop experiment.

199 measured encoder configurations, 11 transforms each, two robot models and
62 additional scaled-geometry negative configurations yield 5,060 native
products. Maximum independent coordinate difference was 4.76e-16 m.
The saved front output matches the author reader's numeric first-row skip
within 3.54e-16 m; taking the wrong first 60 rows instead differs by 0.462 mm.
The original measured logs contain 31+31 front rows, but the source reader
skips the first numeric row of each; the saved KPI contains 30+30.
We preserve both selected and all-row variants rather than silently repair source.

Front stored model gives 0.221821 mm pooled consistency and 0.001510 mm
50 mm distance distortion. Using all rows gives 0.220680 mm and 0.003689 mm.
Additional left/right source-selected consistency is 0.263379/0.386446 mm
(calibrated) versus 10.3793/11.1439 mm (nominal). These additional locations
are not asserted to reproduce the paper's exact test partition. Table 1 of
the VOR reports Panda3 nominal/calibrated training 8.79/0.184 mm and
test 10.6/0.262 mm. Saved model/partition and nominal initialization are
not established as identical to that table. Preserve discrepancy, not blame.

A global translation [0.1, -0.2, 0.3] m preserves consistency and distance
exactly to numerical tolerance, exposing the absence of independent absolute
Cartesian truth. Scaling translations to 1% compresses scatter to 1% but
creates 49.500 mm mean-distance distortion; variance-only calibration fails.
These are algebraic counterexamples, not physical motions or author data.
Fixture nominal 50 mm separation, 20 mm sockets, 19.9 mm ball and printer
nominal 0.08 mm accuracy do not establish independent Cartesian accuracy.
No optimizer rerun, external reference pose rows, full-paper or hardware pass.
