# Zwerger conditional body-EKF recurrence confirmation

Exact institutional publisher edition DOI 10.1016/j.isatra.2024.12.037,
SHA-256 43f2043edd49095e97a75ddccaa68fbdbb6175c2348c3544040a87ce2ed8ebb6
(16 pages). Page 459 Eqs41–44 and p465 Listing1 visually audited. The body
uses the current **rate**, while the listing's variable named derivative
actually contains next current. Listing covariance output labels also swap
state-order indices. The comparison preserves the ambiguity and does not
endorse either as the author's actual firmware.

```bash
PYTHONPATH=src:. python -m benchmarks.confirm_zwerger_body \
 --source-pdf /private/source.pdf --output /private/fresh
```

Existing d-axis body model with full-cubic approximate Fig4 and tuned
synthetic covariance/gain, 100 us. Exact rational local recurrence/analytic
Jacobian and Joseph-form independent covariance check for 24 correlated
positive-definite cases, all 19 intermediate equations. Existing native
simulator produces 200 accepted samples at 150 electrical rad/s, high-torque
schedule prefix; independent nonlinear body EKF update with Joseph covariance.
A same-old-state listing next-current alternative using the explicit numeric
1/s multiplier shows differing inductance prediction. Separate untuned
full-curve native fixture stops at 18 ticks; conditions differ (speed/gains/
schedule), no causal claim that tuning alone cures it. Neither native case
identifies original machine parameters.

The curve fit, process noise and gains are fixtures, not author's exact
coefficient files, noise realization or Typhoon HIL timing. No successful
identification, source branch resolution, actual machine/FOC closed-loop
or scientific/hardware gate. Fresh existing EvidenceLib record and private
trace/witness CSVs, no raw paper copied.

Native acquisition requires the existing optional SciPy dependency. The NumPy-only confirmation replays the exact stored synthetic model and
host-input sequence from the pinned repository fixture. No native regeneration
is claimed in that minimal environment.

The fixed publication profile now also requires the exact reviewed input
sequence digest at its direct confirmation entry, before replay. Arbitrary
mathematical witness cases remain separate; a modified host sequence is not
the reviewed publication case, even if shape and tolerance checks pass.
All old, predicted and posterior inductances, including the final tick,
must be finite and positive. A changed final current measurement is rejected.

## Portable reviewed archive
The exact 200-input fixed publication profile now loads the checked-in
**synthetic** archive `benchmarks/fixtures/zwerger_body_reviewed.json` (SHA-256
`9e61863be67d77fb992f3eba885b0355e54566d01329ff154f078713c146ddc2`).
The source fit uses NumPy QR/solve and closed-loop floating arithmetic; native
samples can differ between BLAS/platforms. Do not regenerate and then assert
byte identity as a test of the archived profile. Archive model and input digests
remain the same exact pins. No PDF, author measurements, or user data is in this
fixture. NumPy-only tests now exercise the public fixed confirmation with the
bundled synthetic fixture, and do not require operator receipt files.

Publication separately runs the same native cases with SciPy, requiring the
same case signatures and 200/18-tick completion/guard outcomes, independent
endpoint and Jacobian differences below 1e-6, all four held input ports within
2e-7 in their respective A/V units of the reviewed archive, and the fitted
coefficients within the stated tight numerical tolerances. The fresh trajectory
does not become the pinned publication input. The receipt's archived acquisition
summaries remain immutable; a separate boolean denotes fresh behavioral
revalidation. The local receipt hash is platform-specific if independently
computed numerical summaries vary; panel verification matches the explicitly
reviewed local report, not every platform's report by fiat.
