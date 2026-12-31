# Gier S7 refactored Motor-CAD maps — source-only static numerical gate

Existing fixed24 target 10.3390/en17236096 links the design companion
10.3390/en17194796; official CC BY article dated 25 September 2024,
[section 3.5 and supplementary inventory](https://www.mdpi.com/1996-1073/17/19/4796#sec3dot5-energies-17-04796).
The original publisher indexed text explicitly identifies S7 as refactored
efficiency/loss maps, S8/S9 as raw results of the same Motor-CAD simulation.
Companion PDF binary and original optimization configuration are not obtained
in this gate. Original official ZIP was restored from an authorized private
Library copy, exactly 9,556,860 B SHA
d1d1df8c2da700e2536567fbd2ea1d05bb8bba72e7dead7308c66ad37589b35a.
The original S7 member 1,468,197 B SHA
b800aeefe0da281cc63fd9a284a44c21ccd2e43e393571c32f98d99a4c42e7f7;
S9 4,598,272 B SHA
374f4c8583329dda4d0f872480267111f29b5fe96455a55ec41ee8de05d4534d.
No source bytes or author images are committed or redistributed.
This does not rerun the S6/saturation or S8/S9 static port studies.

Ten S7 maps each have 171 speed rows (0 to 17,000 rpm by 100) and 87 shaft
torque columns (0 to 170 Nm by 2, plus 170.8). All ten have exactly
8,064 finite and 6,813 literal NaN cells, and their shared finite mask is
exactly the stored TrqMax envelope. This is dataset coverage, not a verified
physical feasible region. Envelope max 171.800952 Nm and 80.199647 kW;
S7 peak efficiency 98.089100%, peak total loss 5.532421 kW. These agree in
headline precision with the companion text 171.8 Nm/80 kW/98%/5.5 kW.
Raw S9 row-wise maximum torque differs from S7 envelope by at most .0008783 Nm.

S9 has 118/171 rows with backward torque segments (1,114 segments).
Independent candidate interpolation follows raw adjacent segments at each
same-speed requested S7 torque, no sorting, extrapolation, arbitrary
selection among multiple segments or propagating from masked cells.
8,014 unique nondegenerate segment hits, 50 multiple segment hits
retained as unresolved (including shared endpoint/duplicate candidates),
zero outside or single flat segment. All 50 occur at zero torque,
12,100–17,000 rpm; S9 has 160 flat zero segments. Multiple adjacent witness
segments are not necessarily multiple physical branches. S7 current labels are generic A;
S9 peak-current comparison is conditional, not inferred author units.
Maximum residual for candidate linear interpolation is Id .383315 A,
Iq .273669 A, total loss 22.10522 W, efficiency 5.24249 percentage points.
These comparisons need not reproduce the author refactor algorithm;
the source does not specify branch selection or interpolation details.

For 7,807 positive shaft-power cells, calculate independent same-cell
efficiency 100*omega_mechanical*T/(omega_mechanical*T+Total). Against
the S7 stored efficiency, 170/130/31 cells disagree by strictly more
than 1/5/10 percentage points respectively; RMS 2.101387 pp.
Worst is 15,900 rpm, 2 Nm: stored 42.130886%, Total 403.622760 W,
ratio 89.189770%, delta -47.058884 pp. Independent check of this exact
unique raw adjacent bracket 0 to 4.482017848765701 Nm gives alpha
.446227585; raw efficiencies 0 and 94.41569166111636%, losses
373.18839459900653 and 441.3920786718929 W. Interpolating fields independently
gives 42.13088606379263% and 403.62275982210303 W, agreeing with S7 stored
fields to numerical precision. Interpolating a ratio is not the same as
taking the ratio of interpolated quantities; this witness directly
explains the same-cell discrepancy under the tested interpolation. Zero shaft-power cells (257) are
excluded from positive ratio comparison; all stored efficiency values
there are zero, including the 0rpm/0Nm denominator-zero case. Never divide
at that origin. No denominator-negative finite cell. This is a numerical
compatibility mismatch between published fields, NOT a physical energy
violation or author error; independent interpolation of ratios and loss
values, endpoint or branch policy may differ. Copper total equals AC+DC
to 1.05e-11 W; residual after subtracting displayed copper/iron/magnet
categories spans 0 to 94.17493 W, not assumed to be unmodeled physical loss.

The refactored grid and raw export are related simulation assets, not
independent empirical replicates. Neither gives an optimization objective,
candidate search set, temperature dependency, controller or complete
constraint/solver configuration; therefore actual loss-optimality and
author optimizer remain unconfirmed. No new native hold, full-paper
acceptance, physical hardware or efficiency acceptance is claimed.

```sh
PYTHONPATH=src:. python -m benchmarks.gier_s7_refactoring \
  --companion /authorized/fem.zip --output /private/fresh.json
# same arguments + --verify-only verifies exact previously emitted bytes
OEAL_GIER_S7_COMPANION=/authorized/fem.zip PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_gier_s7_refactoring.py
```

Optional source readers SciPy/openpyxl; source-free negatives run with
minimal dependencies. Only aggregate diagnostics published locally.
