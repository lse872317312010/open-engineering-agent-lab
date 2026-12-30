# Zezula 2025 discrete-time ISC model: source-specific Fig.5 steady-state data

This is distinct from the 2026 mitigation controller. DOI 10.1109/TIE.2025.3591680,
IEEE TIE 73(1), 1425–1436; online September 2025. Institutional VOR
[public index](https://dspace.vut.cz/bitstreams/dad73c1b-ee93-4356-b262-fa5fb2f45def/download)
confirmed CC BY 4.0, but direct byte download returned HTML; exact author
[arXiv v1](https://arxiv.org/pdf/2504.12193v1) PDF only is pinned (numbering below
refers to that version). Exact author [Zenodo data](https://zenodo.org/records/15233529),
CC BY 4.0, DOI 10.5281/zenodo.15233529; archive official size 144,624,617,
MD5 a6bda045a0f5183017c0585a564d9798. Only README and steady-state MAT member
were downloaded by official byte range; exact local uncompressed SHA256 pins
and ZIP CRC32 are recorded. Full archive MD5 not independently computed.
README filename for load transient disagrees with ZIP central directory; not used.
No source scripts, Simulink or raw data are redistributed or executed.

Source is 14 named MATLAB timeseries on a common 250,001 × 100 µs clock.
MAT v5 MCOS decoded with optional mat-io 1.0.1 (BSD); exact source hashes
checked before import. The stored angle order is sin,cos, confirmed by phase
speed sign. Source Eq14/15 output inverse and torque use Table I, phase a,
10/25 turns, six series segments and wire inductance Eq33; Eq28 continuous
recurrence independently integrated with RK4, 8 vs 16 substeps, and stationary
voltage rotation vs constant dq, issued voltage k vs k−1 and missing wire.
Compiler uses energy base units A·V·s as Nm; 1,000 actual selected samples.
The final journal text is indexed but the exact VOR PDF bytes are unavailable.

The log contains actual measured currents, processed electromagnetic torque,
and two author-generated parallel predictions (Euler and derived DTM), not
independent physical verification by us. The 20 ms before/after and 1 s settled
windows are anchored to the actual fault flag at 16.572 s. The pre-fault FIU
measurement has nonzero noise and must not be used as exact zero. The source
voltage is controller-issued, not measured terminal voltage. Measured torque
is author post-processed/filtered and is not an instantaneous raw sensor
reference. The one-step independent recurrence is initialized every step
from source model or measured currents, not a continuous original closed-loop
experiment. The lower residual for k−1 vs k in the author's new DTM is observed
but not proof of a hardware timing relation. Do not infer a full source DTM
implementation or generalize to the other six data members.

Run using authorized source directory and optional mat-io dependency:

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_zezula_isc_dtm /absolute/source > result.json
OEAL_ZEZULA_DTM_SOURCE=/absolute/source PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_frontier_zezula_isc_dtm.py
```
