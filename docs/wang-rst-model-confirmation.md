# Wang fixed nominal RST model confirmation

DOI 10.1631/FITEE.1601390, exact 13-page source PDF SHA
97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d.
Page 574 Eq15–20 visually audited. The factor (1-t z^-1) cancels in reference
transfer, not in general in disturbance sensitivity. The fixed 200 electrical Hz,
design 2, 100 us source-conditioned nominal model is pinned; anti-windup and
mismatch are deliberately outside this profile.

```bash
PYTHONPATH=src:. python -m benchmarks.confirm_wang_rst \
  --source-pdf /private/source.pdf --output /private/fresh
```

Independent five-coefficient linear Bezout solve, reference numerator check,
disturbance sensitivity noncancellation, rational affine coefficients across
14 coordinates and all 12 equations, 41 independent arbitrary-state cases,
300 actual existing native acquisition samples. The synthetic native bus is
400 V; 48 V fails equilibrium before any tick. The prior extraction omitted-factor
negative and wrong cascaded state-history epoch negative are retained.
Independent code reuses the original native probe, not a second solver.
Fresh immutable EvidenceLib report and local CSVs; no source raw file copied.
No claim of original author's timing, saturation/anti-windup, disturbance
rejection, mismatched speed, hardware or whole scientific acceptance.

The fixed publication profile now also requires the exact reviewed input
sequence digest at its direct confirmation entry, before replay. Arbitrary
mathematical witness cases remain separate; a modified host sequence is not
the reviewed publication case, even if shape and tolerance checks pass.
