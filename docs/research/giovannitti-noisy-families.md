# Giovannitti virtual backlash sensor: exact author noise-family audit

DOI 10.1007/s10845-022-01934-z, existing paper only. Institutional paper was
previously read online; no binary PDF digest is asserted. Exact existing
author Git checkout 7c81edefe3e61479d234d5080d4627dbbf584733, tree
d185272c73251ddc6b944ca0fa37ef9218d3bdb6, EUPL-1.2 license. Exact prior clean
Speeddata12.xlsx SHA fc6dd8de7a125e48964b5a280a4af143845fd0212ca1988218822ff9d96d855c
and notebook SHA de0330e9b73fcf69dd40bccb564a5fbd115f8bc5a9909fdc126153260b02489d.
New 15 source archive/member byte and Git blob identities individually pinned
from the reviewed local author checkout, including License and both README
files. Exact commit/tree object identities, tracked blob list, working file
hashes, safe bounded ZIP inventory and selected workbook bytes verified.
Only read existing saved notebook text output. No execution of author code,
no source data/code redistribution, no external source acquisition.

```sh
PYTHONPATH=src:. python -m benchmarks.giovannitti_noisy_families --source-root /absolute/authorized/author --out /absolute/local/new.json
PYTHONPATH=src:. python -m benchmarks.giovannitti_noisy_families --source-root /absolute/authorized/author --verify-only /absolute/local/new.json
```

All 15 author noisy simulation counterparts of clean Speeddata12 only
(low files1–5, high11–20), each 2401 samples exact same 2 ms grid; not physical
hardware. Subtract exact clean speed at same time. No new simulated noise.
The README describes Gaussian noise and also states rand()-0.5. Source actual
residual min/max, RMS/std, central skew/kurtosis and lag1 are descriptive,
not a recovered RNG or proof of population distribution. Low std
0.106–0.109 rps, kurtosis1.780–1.818; high std0.159–0.163 rps, kurtosis
1.777–1.853. Bounded residuals and kurtosis near the uniform theoretical
1.8 (Gaussian 3) support uniform-like rather than Gaussian-like sample
behavior. No inference of author intent or general paper error.

All pairs of aligned residuals compared; positive scaled family if
max absolute residual after independent least-squares scalar relation
≤1e−10rps. Actual high16=high17 exact numeric arrays even though source
archives/workbook file hashes differ; both are low3×1.5 within 1.46e−14rps.
Thus only14 exact unique arrays and13 positive-proportional families;
other families maximum observed absolute pair correlation .06039 but
not proven statistically independent. File-level train/test split across
noise strengths risks leakage through this exact shared realization.
Do not count all15 as independent noise draws or new plants.

All30 immutable saved source clean pulse fits evaluated once at original
notebook clock .2/.4s and independently vector-checked; same fixed
parameters also evaluated at printed paper .204/.408 unequal clock as a
negative. 144060 static OEAL compiled outputs total; no CMA-ES, optimizer,
parameter refit, dynamic plant, controller/hardware operation or noise
tuning. Reuse each fixed predicted array for all15 exact noisy counterparts.
900 score comparisons, independent identity MSE(pred−noisy)=MSE(pred−clean)
+MSE(noise)−2 mean((pred−clean)×noise). Keep aggregate only and do not
reproduce source parameters or waveforms.

Choose fixed run9 solely by prior logged clean objective (clean RMSE
.05327859rps), no re-selection using corrupted data. Aggregate pooled RMSE
=sqrt(mean of per-file MSE), separately equal files, exact-array dedup,
equal positive-proportional families (average unique residual members
within each family), low files and high files. Ranking only a diagnostic,
tie tolerance1e−10rps²; best sets are near-equivalent, not claims of
physically different identified parameters. Actual run9 pooled raw
.15532010rps, exact dedup .15416566, family-equal .15465604, low .11957507,
high .17040365; wrong paper clock raw .51037731rps, worse for every450
fit/file pair. Clean-chosen run9 ranks4 in all pooled weightings, best only
one file. Best tie raw7/27, exact/family7/18/27 under declared tolerance;
do not choose an alternate receipt from noisy set. Existing paper-vs-notebook
clock and Eq10 rpm/rps calibration discrepancy retained, no true noisy
backlash labels available and no amplitude/gap inference.

No original full numerical optimizer or author scientific acceptance,
no measured hardware or torque validation. Source author numeric simulation
replay only; actual corrupted-file family observations and fixed-fit
objective sensitivity are reproducible.
