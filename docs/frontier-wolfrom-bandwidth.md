# Borremans et al. Wolfrom mechanical sensing bandwidth audit

DOI [10.3389/frobt.2026.1793978](https://doi.org/10.3389/frobt.2026.1793978).
Exact 12-page open CC BY [publisher PDF](https://www.frontiersin.org/journals/robotics-and-ai/articles/10.3389/frobt.2026.1793978/pdf)
1,838,339 bytes SHA256
`05742eb7844e30ad05a354fc09d39b0346e6081d3fd43cf32a1ecdace5aa3439`.
Eq4a–c, 11–15, Figure3 and Table2 reviewed. Figure3 plot inspected
visually: gear ratio 50/100/222; source K=1e4, JL=1, alpha horizontal axis,
dimensionless y axes without numeric tick labels. No raw measurements supplied.
Do not redistribute source PDF or plots.

```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.frontier_wolfrom_bandwidth \
  --source-pdf "$PDF" --out /tmp/wolfrom-review.json
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.frontier_wolfrom_bandwidth \
  --source-pdf "$PDF" --out /tmp/wolfrom-review.json --verify-only
OEAL_WOLFROM_PDF="$PDF" OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_frontier_wolfrom_bandwidth.py
```

## Native mechanical plant, not an implementation of the author observer

With friction, gravity, damping and transmission error removed, existing
OEAL `joint_rhs` equals Eq4a–c. Mechanical-only two-field inertia/friction
port; no invented electric motor data. Source pins the exact native
`multiphysics.py` byte identity. Frequency state matrix is extracted from
actual native RHS evaluations on unit state/input bases, compared with
independent paper Eq12a/b and two-angle complex displacement solve.
18 combinations using source ratios and conditional alpha points
1,10,50,100,222,300, JL=1 and K=1e4. 432 excitation-port frequency
comparisons scaled error <4.4e-11; independent root solver crossing
difference <2.4e-11 rad/s. Six actual 4-cycle native RK4 sinusoidal load
experiments with analytic periodic initial state, 6,144 ticks, relative
peak error <4.6e-8. This is continuously sinusoidal mechanical excitation,
not a sampled controller or author's measured trajectory.

## Distinct physical boundaries

The backward high-side -3 dB crossing from Eq15 is exactly
sqrt(1+sqrt(2)) = 1.55377 times the undamped elastic pole. Before that pole,
backward magnitude increases, not decreases monotonically. At the pole a
lossless bounded steady-state frequency response is nonexistent and is
rejected. The forward first downward crossing is below antiresonance;
choose the first downward branch explicitly. No quantitative comparison
to Figure3 y-values possible because source axes are dimensionless with
no numeric labels. This is not an inconsistency in Eq15 and not a
guaranteed lowpass detection bandwidth.

With independently selected conditional damping ratios .02/.2/.7,
normalized responses at the original lossless backward crossing are
.7078/.7622/.9227, demonstrating that the crossing depends on unmodeled
damping. These are not the physical gearbox damping estimates. Source
Table2 gives 222:1 and total reflected inertia 1.2445 kg m²; separate
motor/load inertia values not confirmed. Holding that total with five
synthetic inertia splits at illustrative K=1e4 gives backward crossings
278.56–1399.82 rad/s; total alone does not identify bandwidth or real
hardware performance.

At fixed synthetic JL=1, JM=1e-4, i=50,100,222,1000,10000, the normalized
backward high-side crossing approaches 155 rad/s, while absolute
load-torque to motor-acceleration DC gain peaks at i=100, then decreases
to about 1 at i=10000. Relative response shape alone does not guarantee
sensor resolution or detectability. No collision experiment, author
HOSM-DOB/impedance/safety study, motor controls, new hardware test,
or safety certification claimed.
