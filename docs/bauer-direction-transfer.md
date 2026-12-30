# Bauer matched nominal direction transfer (existing paper)

DOI 10.1109/ICIT63637.2025.10965256, author arXiv v1
https://arxiv.org/html/2609.29112v1 (Eq1/3, §II-C and Table I; indexed HTML, not VOR byte verification).
DaRUS DOI10.18419/DARUS-4454 v1.1 CC BY4.0 official registry and exact original CSVs
IDs366059/366100, nominal −333Nm, ±.1745rad/s, 40.4°C. These two author
**identification** logs are unused by the prior 12+3 OEAL subset, not author validation
files. No matched same-torque, opposite-velocity author validation pair was found.
The file columns are theta, theta_TE only: no per-row torque, speed, temperature,
clock or calibration data. Signed angle order independently verifies motion direction,
not actual speed magnitude or matched measured condition. Each has 72,014 rows,
approximately one load-equivalent revolution. Do not redistribute source CSVs or registry.

Fit fixed twenty source frequencies to one complete log with constant offset using
linear least squares; independent QR verifies coefficients. Evaluate opposite log
with no fitted phase shift/offset or branch selection, both training directions.
Compare signed physical angle, mirrored angle, and explicit wrong TE sign in each;
phase-registration ambiguity remains because source absolute-angle alignment cannot
be independently recovered. Offset-excluded metric centers error for evaluation only
and does not retrofit an offset or apply DC as compensation. Same-direction training
RMSE is an in-sample description; not a held-out author benchmark. No comparison
against the author's full polynomial coefficient model. Section II-C explicitly
estimates separate parameter sets for forward and backward rotation; this diagnostic
intentionally transfers a single fitted direction to the opposite direction, so failure
is not a critique or failed reproduction of the author's direction-specific model. The source-data license is
CC BY4; author arXiv text has separate license, not redistributed.

Native OEAL stateless scalar Fourier sum and derivative consume host sine/cosine,
with independent vector arithmetic at 128 actual-angle probes per direction and angle
convention. Check all evaluated measured-angle derivatives for positive kinematic
slope; not a continuous-domain guarantee. No negative-domain extension to the
existing positive-only predictor, no dynamic model, no independent hardware.

Actual result: in-sample 0.01890/0.02119mrad (positive/negative); signed direction
transfer full RMSE .30481/.30467mrad, offset-excluded .04085/.03971mrad.
Measured mean TE differs by .30207mrad. Mirrored-angle offset-excluded .04695/.04596mrad;
wrong TE sign .06051/.05975mrad; no convention chosen from holdout. Thus direction
transfer has large DC error and even offset exclusion leaves more error than in-sample.
These results are for one nominal paired condition, not a causal finding or all-direction
accuracy guarantee. Native slope checks are measured-angle diagnostics only.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.bauer_direction_transfer \
 --source-root /operator/local/source --out /operator/local/new.json
# --verify-only exact output replay on reviewed environment.
```
