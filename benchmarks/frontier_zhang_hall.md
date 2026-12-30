# Embedded Hall stator current reconstruction, exact-source conditional audit

Chao Zhang, Zheng Wu, Zhiyu Liu, Yunkuan Zhou, Yuchen Wang and Wei Hua,
IEEE TIE, online Jan 22, 2026, DOI 10.1109/TIE.2025.3645483.
Official University of Bath accepted peer-reviewed manuscript, CC BY (version
not specified on repository cover). Exact local PDF bytes (1,647,863 bytes,
14 pages including repository cover) are pinned in code. The generated cover
includes download date; future download is not necessarily byte-identical.
The source PDF and original figures/logs are not bundled. No original author
code or logs, calibration records, MCCF or PLL parameter timing available.

Source design: 12-slot/10-pole SPMSM, three in-phase and three anti-phase
linear Hall sensors. Eq10–12 compute d from no-load anti amplitude minus
current anti real phasor, q from imaginary phasor, using a relative phase
calibration; Eq23 substitutes in-phase amplitude for saturation compensation.
Section IV: pure d current 0,-2,...,-14 A, q=0; coefficient .00337,
reported R² .985–.992. The exact source signal gain/amplitude numerical units
were not bound, so the diagnostic uses dimensionless signal units, conditional
base .4 signal units and relative installed angle .27 rad. Not Tesla or volts.
Source actual 44 points at 1200 rpm, d=0,-2.5,-5,-7.5, q=0:2.5:25A, each
stabilized at least 3 sec. Native OEAL transform fixtures use two electrical
cycles at source 10 kHz interrupt (200 samples); **not** source FEA/PLL/closed
loop or actual 3 sec dwell. No plant parameters guessed. Independent real
three-phase sinusoid fit estimates the positive-sequence complex phasor with
per-channel DC offsets, compared to native Clarke/Park mean and generated
Eq10/11/23; both receive a known rotor angle oracle, not a sensorless PLL.
Calibration is generated ideal phasor data with source coefficient: checks
implementation only, does not independently estimate actual measured gain.

Synthetic nuisance conditions: shared saturation contribution .018 times
normalized magnitude sum, unequal (in-phase 40% of anti), gain drift 1%,
phase drift 1 degree, unbalanced ±2%/1% gains and offsets. These are design
counterexamples, not author saturation curves or measured sensor errors.
Short 10 ms window at zero/12/60/120/360/480/1200/-120 rpm shows temporal
rank/condition for DC-separated sinusoid fit. At standstill rank 1 and reject
fit, notwithstanding known-angle direct spatial mean still computed; this
is a model-specific rank issue, not a universal standstill impossibility.
No author filter response or fault-switching simulation claim.

Original Fig23: deterministic PyMuPDF vector drawing extraction from exact
PDF page 11, 12 filled blue markers, black frame maps 0:1200 rpm and 0:12%.
Bounds use entire marker rectangle plus 0.5 pt registration allowance: these
are plot-reading intervals, not author uncertainty bars. First 12rpm marker
center agrees ~9.85% label. 480rpm center ~5.355%, full guarded interval
5.074–5.636% lies above 5%, whereas narrative says below 5% above 360rpm.
Preserve conditional display/narrative discrepancy, not a conclusion about
true raw experiment or error in controller. Other markers may straddle 5%.
Source Fig24 90% response 4.6/4.8 ms at 600rpm; Fig25 max 4.2A zero crossing;
F28379 1290 cycles=6.45µs at 10kHz interrupt (not estimator latency). Fig26
software-masked LEM phase A at 300rpm, q=12.5A; not reproduced physically.

`PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_zhang_hall /absolute/source.pdf`.
Optional PyMuPDF required for exact vector extraction, source checked before
optional imports; minimal NumPy-only tests run phasor, source note, rank and
wrong-source guards, skip actual PDF tests. No source asset redistribution.
