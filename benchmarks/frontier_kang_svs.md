# Kang–Choi low-complexity SVS current-reference generator

DOI [10.3390/en19153621](https://doi.org/10.3390/en19153621), Energies 2026.
Exact public publisher PDF (29 pages) and author MATLAB archive obtained
directly:
- https://mdpi-res.com/d_attachment/energies/energies-19-03621/article_deploy/energies-19-03621.pdf
- https://mdpi-res.com/d_attachment/energies/energies-19-03621/article_deploy/energies-19-03621-s001.zip

Use authorized local copies named source.pdf and supplement.zip. No raw
article/supplement redistribution. The exact ZIP contains two author figure
scripts, but lacks their referenced fixed PCG64 noise CSV, time-series CSVs,
dynamic metrics CSV and sag sweep CSV. No original dynamic replay or
hardware claim. Original paper is simulation-only.

Reconstruct the Figure 1 author 16001-point torque envelope, the SW scalar
reference-generation candidate and the 12000-point projection from the
actual companion script. Compile the source-bound scalar arithmetic core
(Eqs. 7, 9–13, 24) using OEAL; anchor branches and pressure clamp are explicit
external logic, not invented compiler functions. The 100 us sample period
is from the author's dynamic script, but the static probes have no trajectory.
An independent polynomial formulation of the current/voltage feasibility
inequalities and scalar loss stationary points provides an independently
computed global reference, with endpoints included. For Model A only,
actual source J/B and two pole pairs allow native PMSM torque-balanced
equilibrium derivative checks. B/C have no assumed mechanical parameters.

Nine Table 3–4 cases, 61 torques per case, two methods: 1098 candidates,
2196 stateless arithmetic calls, 366 native Model A equilibrium probes.
Table 2 endpoints round exactly; 32 of 54 Table 3–4 scalar cells reproduce
the printed precision, remaining numerical differences are retained.
Average case RMS .804060 A vs .8041, speed-only .885881 A vs .8859.
Effective loss-index mean 7.469727% vs 7.4698%; speed-only 9.645564%
vs 9.6456%. The largest individual penalty difference is ~.00511
percentage points. Independent exact scalar optimizer and author-grid
projection differ by up to .0005611 A; source table is not hardware data.

16 raw SVS candidates required feasible projection. The 500 rad/s 4.5 Nm
request is truly infeasible; a separate static witness uses the companion
dynamic script's 0.995 torque reserve, 4.3368 Nm issued. Static 375 rad/s
4.5 Nm 12% voltage sag lowers SVS raw voltage demand; this is not the
author dynamic sag metric. Negative 10% Lq-underestimate tests exceed actual
196.7 V in two probes (200.60 V and 217.53 V) and one proposed estimated
projection is empty. All failures retained. The loss index is not a
calibrated loss model; no measured thermal/inverter data.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_kang_svs \
 --source-root /authorized/local-input --out /existing-parent/new-output
# Same arguments --verify-only for exact byte replay.
OEAL_KANG_SVS_SOURCE=/authorized/local-input PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_frontier_kang_svs.py
```

Output includes A/B/C.generated.json, result.json, trace.csv and receipt.json.
No SciPy, MATLAB, Simulink or optional plotting stack required.
