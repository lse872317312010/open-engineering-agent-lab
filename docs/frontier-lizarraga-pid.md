# Lizarraga DC measured PID cost rejection witness

Jorge A. Lizarraga et al., *Closed-Loop Learning-Based PID Tuning for DC Motor
Actuators Using Experimental Data*, Eng 2026, 7(8), 397, 7 August 2026,
[DOI 10.3390/eng7080397](https://www.mdpi.com/2673-4117/7/8/397).

The publisher's Data Availability Statement links the author's former
DrLizarraga GitHub path, now
[ lizarragaxyz repository](https://github.com/lizarragaxyz/Closed-Loop-Learning-Based-PID-Tuning-for-DC-Motor-Actuators).
Pin commit `8c74893a15c2c110e880d41eabd0d648bd2dcc93` (August 7).
Repository license Git blob `ee459ebf68c92223b312484cff9e5320e498fc0f`
is MIT; README explicitly applies to its code/data. Paper is CC BY. README
contains prepublication DOI placeholder 10.3390/eng1010000, not the publisher's
actual DOI. Author title, authors, repository URL and campaign description
correspond. No raw files are redistributed by this benchmark.

**Not the paper's nominal 60×8 learning campaign.** Author `data/README.md`
(blob 5ad2ddccc015caaa3dd911b681f803e2a8d00ee6) expressly says exact plotted
realization has not been reconciled with archived files. The first folder
`data_experiments_L298N_A90` spans 60 generations but nonuniform files per
generation. The selected **additional** folder,
`data/data_experiments_DC_L298N_A90`, is dated June 1 and uses 20 candidates
per generation. This witness binds only its first generation: 20 raw .mat
records (87,242 bytes) and matching 3,411-byte checkpoint. File-specific git
blob/SHA-256 and size pins are in the benchmark.

Run on authorized local data obtained from the author's pinned commit:

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_lizarraga_pid \
  /path/to/checkout/data/data_experiments_DC_L298N_A90
```

Optional SciPy MAT reader required; no author code is executed, no dependency
is added to core, no MATLAB/Simulink application or hardware access. Raw
MATLAB MCOS string arrays in E.raw cannot be decoded here; E.data parsed
timestamps, reference, position, bounded PWM and accessible ACK/END record
are checked, but not raw serial byte-level parity. Source file hashes are
verified before decoding. Requested gains match unique checkpoint rows;
ACK rounds to six decimals. The angular output is the logged encoder-derived
position in degrees, not an independent angular sensor measurement.
The command is a bounded PWM numerical command, not measured voltage,
current or torque delivery.

Publisher Eq.13–17 and source `matlab/ObjectiveFunction.m` (blob
162127b71525f7d21afbdb842be82e56bd5993a4) sum sampled error², command²,
increment² with mean timestamp interval, weights 1/1e-4/1e-3; independent
scalar fsum agrees. Penalty Eq.18–19 and
`matlab/PenaltyFunction.m` (blob a75ef0048c9edde0acf7dd026900fd91cc0c6248)
apply Jfail+lambda_y*(max|y|−135)² to divergence. The source is position
control of a 12V brushed DC geared motor at 25ms, not PMSM FOC.
The separate OEAL robustness.tracking_metrics result uses radians and
trapezoidal quadrature; it is **not** silently equated to the degree-domain
sampled objective.

All 20 records are complete 121-sample traces, 0..3s, positive nominal 90°
step at 0.5s, and all 20 **diverge** by the checkpoint definition.
Recorded |position| reaches 2501.407–2532.395° against 135° bound;
all 20 checkpoint valid flags are true (valid completed log, not admissible
control). Direction is negative for these positive commands, but no
cause is inferred. Overshoot metric defined using positive maximum reports
zero; only divergence guard detects the severe adverse sign. The original
Eq.25 checks the first suffix entirely within tolerance; repository
implementation uses the first in-band sample and refuses any later
exit, a difference if reentry occurs. Both produce no settling on these
records. No claim this mismatch impacts the paper's published nominal run.
Source objective metric saturation threshold is 254.5 counts, penalty
checkpoint threshold 255; applicable divergence penalty short-circuits the
other penalties. Exact recomputed total and penalty agree at all 20
checkpoints, maximum objective floating-point error 9.3132e-10.

This is independent numerical re-evaluation of authors' adverse physical
logs, not a model fit, simulation, hardware replication, optimal PID
validation or full scientific acceptance. No positive performance or
stability conclusion may be drawn.
