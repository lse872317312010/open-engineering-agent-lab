# Han linear discrete ESO confirmation

DOI 10.1109/TIE.2008.2011621, printed page 903, Eq. 22 and Eq. 24; reviewed exact
seven-page IEEE edition. The wrapper checks the exact 152,358-byte local PDF
SHA-256 `998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51`.
The underlying model is the existing `classic_han_eso.json`, not a second solver.
The 2 ms period is a synthetic normalized displacement fixture, not the
author's experimental sampling clock. Input `acc` represents supplied b*u.

Linearizing the nonlinear injection as described by the paper gives the
discrete gains 1, 1/(3h), 1/(32h²). The gains are already discrete, not
multiplied by h again. Under state scaling (z1, h*z2, h²*z3), the autonomous
observer transition has characteristic polynomial
z³ - 2z² + 4z/3 - 29/96. The exact rational Schur recursion verifies strict
unit-circle inclusion for both ideal coefficients and the stored decimal
gain point. Applying h again to all three injection gains fails the strict
Schur condition. This proof is for the autonomous observer error transition
only, not the full plant/ADRC or an implementation with unmodeled timing.

The separate numerical witness uses 48 synthetic arbitrary states and the
existing 4,000-sample synthetic classic component sequence. It independently
checks normalized recurrence signals, old-state disturbance, and state timing;
new-state output and incorrectly h-scaled injection are retained as negatives.
No measured hardware, author trajectory, full nonlinear ESO, nonlinear
ADRC feedback, or the unresolved TD interpretation is confirmed.

Run with an authorized local original PDF and new output directory:

```sh
PYTHONPATH=src:. python -m benchmarks.confirm_han_linear_eso \
  --source-pdf /absolute/path/to/authorized-Han.pdf \
  --output /absolute/path/to/new-output
```

The staged output has model, derived synthetic reference/trace CSVs, report and
existing content-addressed ledger. The original PDF is not copied.
