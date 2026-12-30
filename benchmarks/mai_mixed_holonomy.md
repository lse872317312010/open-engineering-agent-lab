# Mai FEM mixed current–electrical-angle holonomy (source-only)

Paper DOI 10.3390/machines11080784; author FEM data DOI
10.5281/zenodo.7866449, v1, previously verified CC BY 4.0. Same four exact
author files pinned by `mai_fem_angle_holdout`, totaling 12,544,007 bytes.
New record-metadata request was rate limited; exact dataset title and individual
creator names were not freshly confirmed. No raw asset redistribution or claim
of a new license grant. README and gamma definition establish a one-electrical-
rotation waveform at fixed current with Id=-Im sin(gamma), Iq=Im cos(gamma).
Time-unit conflict from earlier audit remains; use theta=2π k/60 only.

Under amplitude-invariant rotating dq convention, normalized coenergy W'
has differential

dW' = psi_d di_d + psi_q di_q
    + [T/(1.5 p) - (psi_d i_q - psi_q i_d)] dtheta.

At fixed gamma, transverse derivative reduces to psi·e_r. A radial-current /
electrical-angle rectangular loop must vanish for a differentiable conservative
potential. This is distinct from old fixed-theta current-plane loops, and from
old fixed-current full-angle cycles. No fit, native plant admission or physical
energy simulation is attempted. Gauge depending only on theta cancels on the
two opposed angular edges; explicit smooth test gauge is added before integration.

Two separately declared cohorts A/B, disjoint in gamma, radial current and
rotor sample index; each 270 rectangles (6750 raw grid coordinates). Each
rectangle spans 40 A and 24 electrical degrees across five source knots in
each dimension. No periodic seam crossing, gamma -180 canonical endpoint
included but +180 counterpart excluded, no source endpoint overwrite or
above-rated currents. A/B are **not** train/validation roles; neither cohort is
fitted. Fine/coarse trapezoid and Simpson edge integrals compare quadrature
sensitivity only. Their min/max is not a bound on FEM uncertainty, nor an
exact integral theorem; no mesh-convergence data or numerical error bounds.
Wrong torque sign and omitted dq cross term are explicit hypothetical negatives,
not claims about author implementation.

At exact base 16f749d, fine-Simpson residual RMS A/B 0.0018991/0.0026595
normalized J, max 0.0077172/0.0109971. All four quadratures have same
strict nonzero sign (1e-12 floor) on 77/53 rectangles respectively. Fine
quadrature lowers residual versus coarse but does not prove convergence to zero.
Quadrature span RMS 0.0119624/0.0148272 normalized J. Gauge cancellation
<=8.33e-17 J; independent scalar Simpson (raw current directions, explicit
opposite edge sums) agrees <=8.77e-16 J. Wrong torque sign RMS 1.07999/1.05857 J,
omit cross RMS .539287/.528516 J. Evidence retains an unresolved conservative
angular admission gate; differences are not proof of physical nonconservation.
No inferred source hardware, closed loop, ILC/NN, or scientific acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.mai_mixed_holonomy \
  --source-root /private/mai-exact --output /private/fresh-result.json
OEAL_MAI_SOURCE_ROOT=/private/mai-exact PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_mai_mixed_holonomy.py
```

Actual normal 4/4, true minimal 3/3 plus expected optional SciPy/source replay
skip; two full-source fresh result files byte identical. No old diagnostic replay.
