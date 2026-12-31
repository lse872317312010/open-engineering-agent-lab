# Khorshidi: nominal publishing epoch and derivative holdout

DOI 10.1109/ICRA55743.2025.11128710; official author publication page
and arXiv:2409.09850v2 exact manuscript bytes e0ad20a0… not IEEE VOR.
Author repo commit 016dcd15b9bda8af5fb5660debde98cb9393bf53,
BSD-3-Clause license; selected original q/dq/ddq/contact, license, README
and source convention files pinned by bytes, SHA256 and Git blob.
No raw record redistribution or author code execution.

AAM §V-B states 100Hz sensor publishing and forward/backward fifth-order
Butterworth filtering at 10Hz of velocities, accelerations and torques.
The exact public demo instead defaults to normalized cutoff .15 (at
100Hz, 7.5Hz), filters dq/ddq/tau and leaves q unchanged. The file's
actual preprocessing and original experiment implementation are unknown.
The demo data has 10,500 rows, while source reports 10,000 identification
samples; actual author train/test membership and trajectory boundaries
are not supplied. No inferred clock, author error, or named gait split.

Predeclared indices 0:3500 calibration and 7000:10500 heldout,
middle 3500 excluded; 100-row discard on each side of each block.
Compare all 7 relative row offsets −3..3 on fixed 3300 rows ×12
joint channels (not free-flyer), including central finite difference,
forward interval/trapezoid endpoint comparator and old-style forward
left comparator. Positive offset means later comparator row only.
One common lag per channel/metric chosen on calibration, deterministic
tie rule zero/small absolute/signed; heldout frozen and zero results
reported plus all comparisons. No heldout tuning or calibration gain.
Binary contact flag stable window (all offsets ±4 matching)
is only a diagnostic stratum, not named physical gait or actual slip.
Wrong-sign central control and independent scalar sum-of-squares parity.

Raw arrays versus additional offline filter hypotheses 7.5Hz/10Hz
(fifth-order Butterworth SOS forward/backward, separately on each
block's dq/ddq; q unchanged). No filter across train/heldout, edge
discard exceeds finite differences and simple filter padding; no claim
of exact original filtering or independent author trajectory. Numeric
source decode uses float64, not demo float32.

All 18 calibration selections choose +1 row. On heldout, all 12
central/trapezoid comparisons worsen, six forward-left improve.
Forward-left is an interval comparator, not a centered timestamp.
Recorded central q→dq heldout zero→frozen 1.46647→1.54038rad/s;
dq→ddq 43.58806→47.25800rad/s². Additional filtering reduces
dq→ddq zero-offset errors (13.36462/16.26486rad/s²), but q→dq
worsens (1.59916/1.54488rad/s) for 7.5/10Hz respectively.
Conditional filtering and shifts cannot establish physical delay.
Calibration stable contact flag windows 3300/3300, heldout2032/3300;
remaining1268 transition windows have larger raw zero errors.
Different record sections, not independent trials. No old contact
projection, native dynamics, force or inertial identification,
device-clock inference, or hardware verification.

Run: `PYTHONPATH=src:. python -m benchmarks.khorshidi_joint_clock_holdout /private/source`
