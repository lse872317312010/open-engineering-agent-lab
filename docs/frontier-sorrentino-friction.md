# Sorrentino et al. harmonic-drive friction model port and measured-data diagnostics

I. Sorrentino, G. Romualdi, F. Bergonti, G. L'Erario, S. Traversaro,
D. Pucci, *Physics-Informed Learning for the Friction Modeling of High-Ratio
Harmonic Drives*, IEEE-RAS Humanoids 2024,
[DOI](https://doi.org/10.1109/HUMANOIDS58906.2024.10769966).
Exact 8-page [author arXiv v1](https://arxiv.org/abs/2410.12685v1) PDF,
1,618,585 bytes, SHA256
31c880acab84e90576aef423efb076207be6ee6bd7ccd8b458c25dff8121b053;
not IEEE conference VOR bytes. Author [Git repo](https://github.com/ami-iit/paper_sorrentino_2024_humanoids_friction_estimation)
revision bd21fa7813ec37475568b067f427197c05f18089, exact seven static source/config
blobs and two public training MATs. No author code executed, no private path
or source file redistribution. Author training [dataset](https://huggingface.co/datasets/ami-iit/sensorless-torque-control)
revision 9de38d3036dd118e6b01c11b2052c8d0d7a6c76d declares BSD; exact local
public metadata pins and LFS pointers verified. The two selected l_ankle_roll
files are stored operator-locally as sinusoid.mat (15,699,041 bytes; LFS
SHA 1d1137dd49523e82ec082b58fd76a97690624fd320a222a341f9dbcc0089b37c)
and ramp.mat (52,078,616 bytes; LFS SHA
dbdb34e8eaca9ef6493561d2d8ae045821dbe23e8ab6f907995727494d6d81dc).
Resolve exact names from pinned l_ankle_tree.json. Separate public experiment
dataset has no explicitly confirmed independent license and is not used.
No untrusted pickle, checkpoint or MAT object execution.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_sorrentino_friction /absolute/source
OEAL_SORRENTINO_ROOT=/absolute/source PYTHONPATH=src:. python -m unittest discover -s tests -p test_frontier_sorrentino_friction.py
```

Optional h5py and SciPy are needed for actual source replay only. Wrong source
is rejected before optional imports; basic ports/compiler tests run in minimum
NumPy-only environment. Use ordinary local authorized decoder installation.

## Actual source inputs and epochs

120,629 resampled measured records: 26,354 (sinusoid, 4 chunks) and
94,275 (ramp, 39 chunks). Exact source names bind l_ankle_roll across all
selected signals. MAT units metadata are n.d.; source equations, loader and
config jointly support SI positions/rad, speeds/rad/s, current/A interpretation.
MAT timestamps/explicit chunk IDs agree across selected current, angle, speed,
acceleration and current-mode ports. Source paper current controller 20 kHz,
original telemetry 500 Hz, offline resampling 1 kHz; observed median sample
interval 0.999928 ms, inter-chunk gaps up to 4.307354 s. There are 779 potential
20-sample history windows spanning chunk boundaries if concatenated naively.
Author training helper explicitly excludes history across chunk boundaries;
eligible count without unavailable load gate is 26,278 + 93,534, not verified
original training samples.

Author signed gear ratio −160, torque constant 0.066468037 Nm/A. Independent
fit of motor angle vs output-joint angle gives −160.172642 / −160.258128,
filtered velocity ratio −160.093343 / −160.200011; raw velocity −153.148031 /
−159.123594. First-sample offset feature vs per-chunk reset differs at maximum
0.085807 / 0.127129 rad motor side, not verified elastic twist. No source
motor inertia or independent joint-load torque in selected MATs; the exact
iDynTree/URDF pipeline generating author tauj has not been recovered.
Consequently Eq2 inferred-load outputs are explicitly not measured truth.

## Current filtering and friction branches

Source RobotDatasetLoader uses order-five Butterworth 100 Hz (1 kHz processing),
zero-phase global filtering across a file, after replacing first two and last
three measured samples with goal. Its kinematics preparation, by contrast,
filters per chunk. Static independent reconstruction on exact measured input
compares global zero phase and per-chunk zero phase with identical endpoint
replacement, and a separately initialized per-chunk causal branch.
Global-vs-chunk current max within ±20 samples of boundaries is 0.240842 A
(sinusoid) and 1.675319 A (ramp), equivalent current-to-joint torque
differences 2.561327 / 17.816823 Nm, not measured torque nor proof of author
firmware artifact. Global-vs-chunk RMS over all samples .003476/.016101 A;
causal-vs-zero-phase RMS .061020/.068760 A. Filtering zero phase is offline
not a real-time motor filter. Motor current peaks 1.065608 / 3.638 A, desired
0.899976 / 0.842867 A. Desired-vs-global-measured-current-derived Eq2 output
RMS differences .867680/.956887 Nm.

Source CV Table I ankle ka10.53, kc1.2Nm, kv.24; SCV ka2.78, kc1.0005,
kv.29, ks6, vs.13rad/s, alpha.6. Printed Eq4 fractional power uses signed
velocity without visible absolute value. Standard floating real power is
invalid for 59,790 negative measured velocities; explicitly absolute-velocity
continuation is an independent branch. An exact rational 3/5 signed real
continuation is mathematically possible but implies growth at negative speed,
producing maxima 102.966/93.355 Nm; retain as adverse diagnostic only, not
implemented source interpretation. The public helper instead uses exponent
2, near-sign tanh(v/1e−10), and config Fc/Fs/Fv/Vs distinct from Table I.
The separate fitting helper uses exponent2 and either near-sign tanh or hard
sign; no source fit/checkpoint binding. Paper Table II 350 epochs vs public
ankle config 700, not evidence for which was executed. Independent outputs:
absolute SCV vs CV RMS differences .126658/.090182 Nm; public helper vs SCV
.756496/.652195 Nm. Treating motor velocity as joint speed yields max friction
38.920/38.346 Nm, wrong positive ratio vs signed yields inferred load RMS diff
10.6493/8.07574 Nm. 2,000 actual source state probes through OEAL compiler
using dimensionless nonlinear factors and Eq2/4 arithmetic exactly match
independent scalar check (0 Nm max difference). No closed-loop simulation
of source robot, no independent hardware, no author PINN weights or joint
load/true friction reproduction. Current-derived load is not a measurement.
