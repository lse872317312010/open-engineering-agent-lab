# Private Kotov servo backlash telemetry diagnostic

Boris Kotov, *An open-source test stand for backlash measurement in low-cost
UART servo motors*, HardwareX 26 e00767, published online 2026-03-28,
DOI [10.1016/j.ohx.2026.e00767](https://doi.org/10.1016/j.ohx.2026.e00767).
The paper's public VOR HTML (PMC13087586) supports Sec. 7.1 equations 1–2
(reverse-direction encoder means), Sec. 7.2.1 equations 3–7 (counts, angular
and lever-tip displacement) and Table 4. Its PDF binary is not verified.

Author deposit DOI 10.5281/zenodo.19261714; file metadata/rights unresolved.
The public data repository is
https://github.com/roboninecom/Measuring-Backlash-in-Popular-UART-Servos
at commit 5273b56230f38cae1201103dc30d64b2ceebf3ef. Its LICENSE explicitly
covers hardware/documentation (CC BY 4.0) and software (GPLv3), but does not
explicitly identify telemetry files. Do not redistribute data, outputs or
derived calibration tables or claim commercial rights. The operator must
have permission for this private local research; a CLI flag is an
acknowledgement, not a grant. Do not execute author software.

## Local inputs and commands

Create a private directory with exact CSV bytes from the specified commit.
Copy the five original paths `logs/motor_telemetry_<name>.csv` to local
`<name>.csv`, where names are `single`, `single_3250`, `nocomp2`, `comp2`,
and `pgain_zero_db`. SHA256, lengths and Git blob identities are pinned
inside the CLI, not inferred from names. No paper data are checked in.

From the OEAL repository:

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_kotov_private \
  --source-root /private/kotov --out /private/kotov-audit \
  --authorized-private-input
PYTHONPATH=src:. python -m benchmarks.frontier_kotov_private \
  --source-root /private/kotov --out /private/kotov-audit \
  --authorized-private-input --verify-only
```

Output directory must not exist on first run; it is published by same-parent
rename in a trusted private filesystem. Verification recomputes all results
and checks exact receipt bytes/inventory. No network, author execution,
funding, hardware, or simulation service. The output contains no raw
telemetry rows, but aggregate results and window outcome metadata still
remain private. Trusted checkout/source/output roots are required.

## Scientific scope

Group contiguous target states with a DUT hold request of 2047 and an
alternating puller request. Require paired stretch/release windows and at
least three logged rows per phase. The stricter test of the final three
loaded samples all within the puller acceptance limit admits none; keep its
outcome per attempted pair. The conditional variant retains the last one
to three valid stretched samples within 100 encoder counts and requires the
last three release samples to be within 4 counts. These are independent
diagnostic criteria, not an exact copy of author analysis. All five datasets
retain the raw count of 1669 rows and 75 attempted pairs, 60 admitted and
15 rejected. Four all-blank startup position rows occur at non-home
targets; retain counts, do not impute. No calibrated force time series.

Compare static means in count, degree and arc displacement via the OEAL
compiler with independent scalar arithmetic. Compare first-half and
second-half chronological windows per file; a missing direction yields
null metrics, never a zero-error result. The data are author telemetry,
not new hardware or dynamic closed-loop validation.

Conditional Table 4 comparisons demonstrate close results for the single
STS3215 (loaded 14.667, unloaded 7.000 counts vs reported 14.78/7.03)
and the dual configuration (worst of two DUTs 7.667/5.222 vs 7.67/5.33).
Do not promote STS3250: only four of 18 pairs qualify, the early training
split lacks one direction, and 4.667/0.333 differs from reported 3.78/1.48.
The two extra logs are not Table 4 conditions. A fractional mean count is
not a claim of single-measurement sub-count resolution. No source PDF,
true backlash separate from controller/compliance, author load waveform,
full model or independently reproduced hardware proof is established.
