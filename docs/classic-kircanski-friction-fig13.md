# Classic7.4 Kircanski Fig13 signed Coulomb residual and port-work gate

Exact Kircanski et al. 1997 PDF, 26 pages, 2,287,736 bytes, SHA-256
`8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6`.
Existing historical classic7.4 identity; preserves Fig6–9 contact ramps,
Fig11 stiffness, Fig12 hysteresis, Fig14 FRF and Fig15/16 free motion.
Distinct original measured Fig13 residual display (p229/PDFp16),
not a recovered time series or independent measurement.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_kircanski_friction_fig13 \
 --pdf /absolute/source.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_KIRCANSKI_FIG13_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_kircanski_friction_fig13.py
```

Exact PDF/native core pinned; optional Pillow/Poppler for actual figure
only, exclusive fresh output, no overwrite. No source graphic/raw
waveform redistributed.

Sec3.2 prose says Fig13 is plotted against torque-sensor output; the
printed graph horizontal axis says **Rotor angle [deg]**. Preserve
literal axis, never reinterpret it as torque. Fig13 vertical axis is
friction torque **Nτm−τ [Nm]**, not τm, and Sec5.1 Eq25 describes
the motor-side residual τm−τ/N under slowly varied motor current,
fixed output link and negligible velocity/acceleration. Source gives
motor-side direction-dependent B+ = .008 Nm and B− = −.007 Nm.
N=50, hence correct reflected signed constants +.4 and −.35 Nm.
The source constants were estimated from this very graph; comparing
them with selected visible intervals is corroboration, **not**
independent held-out experimental validation. Source loops have no
time/direction labels; positive/negative ink bins are not known
motion direction. Exact commanded current amplitudes, clock, speed,
and synchronized torque/angle/velocity data unavailable.

Actual 220dpi page p16; graph axis x419..1483 −15..15deg,
top/bottom y225..1000 at left and 222..998 at right represent
+.8/−.8Nm, account for slight scan skew. Selected 16 x columns,
two sign ink bins each (32 union boxes); reviewed local vertical
bands avoid nearby isolated grid edges, require ≥3 dark pixels in
7 columns, ±3 column/row tolerances. Dotted grid and trace may
overlap, broad graphic ink span only, not raw samples or statistical
uncertainty; source time direction and cycle association unknown.
Eight central columns approximately −4.3..+3.9deg and eight outer
columns −9.0..−5.9/+5.8..+8.9deg; outer display probe, not author
independent holdout. Source sign near reversal may be ambiguous,
one positive box touches zero; don't claim missing force sign.

Correct reflection inside 29/32 selected sign intervals:
central +7/8, −8/8; outer +6/8, −8/8. Unreflected motor torque
only 1/32 (outer near-zero overlap); N² torque scaling 0/32.
The three positive-ink misses retained (central −4.26deg,
outer −5.89/+5.84deg). This supports torque-coordinate mapping,
not a claim that constant Coulomb law matches all source cycles.

Conditional sensitivity: transfer source later free-motion estimates
Jmw=8e−6kg·m² and Bmw=.00064N·m·s/rad to a declared prescribed
motor angle ±12° sin/cos cycle, 0.1/0.5/1Hz (not original source
frequency). Signed residual N(Jmw·θddot+Bmw·θdot+B±).
At source angle center, choose sign of candidate velocity from ink
sign only as hypothesis, not recovered direction. All rows are
within assumed travel. Matching combined signed boxes 29/32,25/32,
21/32 respectively; increasing inferred speed does not rescue
source ambiguity. Max reflected viscous terms .00421/.02106/.04211Nm,
inertial .0000331/.0008268/.0033073Nm; source actual speed unavailable.
No claim source reversal waveform recovered.

Native RK4 integrates prescribed angle and work (not a freely
solved original rotor/load plant); split turning points exactly,
400 and 800 steps per half. Independent analytic per-cycle
Coulomb work 2A(B+−B−)=.0062831853J, viscous πB A²ω,
inertia net zero. Motor residual total work .0063386003/.0065602601/
.0068373348J for three conditional frequencies. Reflected torque
N·residual integrated against equivalent rotor angle θ/N gives
the same work; against unscaled θ overestimates by exactly N=50.
Equivalent coordinate is not actual load motion: actual fixed
output-port work is zero by declared constraint. 7,200 native
steps; max coarse/fine angle error 1.11e−16/8.33e−17rad, max work
error 4.15e−13/2.63e−14J; keep dimensions distinct.
This checks frame/work consistency only, not full physical motion,
controller, friction state or author experiment.

Complete runs initiated with OPENBLAS_NUM_THREADS=1 and 9 matched
byte-for-byte SHA-256
`9c535365cf13a7784a97990d31232fe7a98796f264afbc4880265bcf964141b5`
on reviewed runtime; no cross-platform guarantee. No original
scientific or hardware acceptance.
