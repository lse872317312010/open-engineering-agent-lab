# Haddadin classic 8.1 Fig. 6 momentum observer display comparison

DOI 10.1109/TRO.2017.2723903. Authorized original local classic source batch
member `papers/2017_Haddadin_robot-collisions.pdf`, 2,124,082 B, SHA-256
9c77965309d17cb2e4c1a5ae9b6975af47e539fdd86141886f20ea551dcf7d7f,
21 pages; IEEE paper author laboratory public copy, specific redistribution
license unconfirmed. No raw source/figure or reconstructed graph redistributed.
Existing classic 8.1 line-of-action geometry previously verified and unchanged.

Source page 8 Eq47–48 ideal scalar momentum residual
r_dot=KO*(tau_ext-r), with exact momentum-model assumptions. Fig6 p13
caption bottom momentum gain 150 s^-1, top velocity observer gain 15 s^-1,
two initial configurations. Only the bottom red/blue vector line display
intervals are compared. Top velocity observer Eq41 dynamics depend on robot
inertia, so a scalar gain-15 alternative is a negative comparator, not a
reproduction of that observer. Actual M(q), friction, measured input,
initial model states and original sample clock unavailable.

Exact PyMuPDF 1.26.6 vector extraction: reviewed outlined labels
0:20:140 ms and 0:2:10 Nm, t[ms], tick geometry, color/style and line
inventory checked; no glyph rasterization. Detached legend swatches excluded.
The gray displayed 0-to-10-to-0 Nm input is interpreted conditionally as a
piecewise-linear ramp at displayed transition edges. These are graphic
coordinates, not source sample times. Fit only the axis alignment from
printed tick anchors, not the model gain. Time anchor max 0.01442 ms,
torque 0.005084 Nm; half stroke plus axis residual defines local selected-time
aperture (~0.349 ms), vertical stroke/axis residual bounds interval.
This is a display aperture, not an instrument or confidence interval.

17 fixed local time samples, both stored red/blue response lines, 34
comparisons; no path coordinate stream retained in output. Exact affine
input update and existing OEAL RK4 (maximum step25us, segment boundaries)
agree on all conditional branches to 6.86e-12 Nm. Source 150 s^-1 gain
34/34 within display intervals. Wrong gain15 4/34; wrong sign 10/34;
2 ms shifted input16/34; illustrative +0.5 Nm additive torque disturbance
2/34. Offset starting at displayed time zero is a chosen model mismatch
witness consistent with source disturbance form (Eq53), not measured friction.
No fit, exact waveform/error, hardware, contact force, motion safety,
full robot observer, or independent scientific acceptance claimed.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_haddadin_fig6_momentum \
 --archive /private/OEAL-classic-paper-source-batch1.zip --output /private/fresh.json
OEAL_HADDADIN_ARCHIVE=/private/OEAL-classic-paper-source-batch1.zip PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_classic_haddadin_fig6_momentum.py
```

Optional exact vector decoder required for source replay. Source-free
analytic tests in the minimal environment; no science claim from skipped source.
