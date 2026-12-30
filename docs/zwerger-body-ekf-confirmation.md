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

Native acquisition requires the existing optional SciPy dependency. The
NumPy-only confirmation can replay the exact stored model and host-input
sequence from a private wrapper output; tests use `OEAL_CONFIRMATION_ZWERGER`
for this fixture when SciPy is unavailable. No native regeneration is claimed
in that minimal environment.

The fixed publication profile now also requires the exact reviewed input
sequence digest at its direct confirmation entry, before replay. Arbitrary
mathematical witness cases remain separate; a modified host sequence is not
the reviewed publication case, even if shape and tolerance checks pass.
All old, predicted and posterior inductances, including the final tick,
must be finite and positive. A changed final current measurement is rejected.
