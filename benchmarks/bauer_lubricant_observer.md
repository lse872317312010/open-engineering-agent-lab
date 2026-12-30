# Bauer thermal observer: one measured-input holdout

Exact paper DOI [10.1109/IECON58223.2025.11221072](https://doi.org/10.1109/IECON58223.2025.11221072),
[author text](https://arxiv.org/html/2610.23881v1); dataset
[10.18419/DARUS-5015](https://doi.org/10.18419/DARUS-5015), CC BY 4.0.
Download the exact public original file
[validation/heat-up/theta_dot=0p6283.csv](https://darus.uni-stuttgart.de/file.xhtml?fileId=381729&version=1.0),
5,413,972 bytes, SHA-256
`99b2e1b1d1f74eef3afa19c7c87fe2a6cd28a94dc1774628cad45c4f5c1d3f46`.
No raw file is redistributed here. Neither author MATLAB script is executed.

From a trusted reviewed checkout, private output parent, and fresh empty Python
cache prefix, with the original file supplied by the operator:

```sh
cache=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX="$cache" PYTHONPATH=src:. \
OPENBLAS_NUM_THREADS=1 python -m benchmarks.bauer_lubricant_observer \
 --source-csv /path/to/original.csv --output-dir /private/fresh-result
PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX="$cache" PYTHONPATH=src:. \
OPENBLAS_NUM_THREADS=1 python -m benchmarks.bauer_lubricant_observer \
 --source-csv /path/to/original.csv --output-dir /private/fresh-result --verify-only
rm -r "$cache"
```

The benchmark verifies exact input identity and native RK4 source identity,
publishes receipt and one-second decimated trace atomically, and independently
recomputes both in verify-only mode. Exact bytes are deterministic within the
same numeric environment; this is not hostile-host attestation.

Source Eq. 1 uses absolute friction power; Eq. 7/9 signed power differs in
general, but the measured file has no negative torque-speed products.
The explicit negative comparator and rejected synthetic sign mismatch preserve
that boundary. Table I capacities and conductances, Luenberger gain, and the
two-node heat balance are source-derived. Native RK4 runs 86,400 intervals at
25 ms, with measured power, ambient and housing temperature held over each
interval; independent Cayley-Hamilton exact-ZOH reference is separate.
Both model and observer start at measured initial temperatures and at an
additional lubricant offset of -10 K. Actual temperature channels are in
Celsius; errors are in kelvin.

This is one of eight validation logs, not reproduction of source Table II.
Measured friction replaces the unavailable fitted Stribeck coefficients.
No fitting, KF, native motor closed-loop simulation, full paper acceptance,
or independent hardware verification is claimed.
