# Khorshidi Spot contact-nullspace projection diagnostic

Shahram Khorshidi, Murad Dawood, Benno Nederkorn, Maren Bennewitz and
Majid Khadiv, *Physically-Consistent Parameter Identification of Robots
in Contact*, ICRA 2025, pp. 677–683,
DOI [10.1109/ICRA55743.2025.11128710](https://doi.org/10.1109/ICRA55743.2025.11128710).
The robot lab [publication page](https://www.hrl.uni-bonn.de/publications/2025/khorshidi25icra)
links the author manuscript and data/code.

The exact source read is the 7-page author arXiv v2 manuscript dated
2025-03-18 at https://arxiv.org/pdf/2409.09850v2 , size 2,596,806 bytes,
SHA256 e0ad20a029efb51d1f628619adeafeb7e2d4c98b0231c86daa3f43e8d08c26d1.
It is not the IEEE version of record. Equation (1) includes generalized
torque and contact force; (2a) and (6) project the motion equation by
P=I−Jc†Jc. This audit addresses the projection only, not the full
identification or physical consistency constraints.

Public author repository
https://github.com/ShahramKhorshidi/legged_robot_system_identification
commit 016dcd15b9bda8af5fb5660debde98cb9393bf53; root BSD-3-Clause
license, University of Bonn 2025. The five plaintext author data arrays
and URDF/config are retained privately. No data redistribution. Source
code is read to audit conventions; no author code, Pinocchio, model
assets or solver execution.

## Local inputs

Use a private root containing:
- `paper.pdf`: exact author arXiv v2 manuscript above.
- `author/`: locally obtained exact repository commit with the five
  `data/spot_robot_{q,dq,ddq,tau,contact}.dat` files,
  `files/spot_description/spot.urdf`, `spot_config.yaml` in the same
  directory, and root LICENSE/README.md plus the source convention files
  `demo/run_identification.py` and
  `src/dynamics/{quadrupd_dynamics,rigid_body_dynamics}.py`.

Every selected member has length, SHA256 and Git blob identity in the
CLI. Author code/URDF meshes are not executed or loaded by a simulator.
The root does not need network or any vendor application at runtime.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_khorshidi_spot_contact \
  --source-root /private/spot-source --out /private/spot-audit
PYTHONPATH=src:. python -m benchmarks.frontier_khorshidi_spot_contact \
  --source-root /private/spot-source --out /private/spot-audit --verify-only
```

First output directory must be new; publish by same-parent rename in a
trusted filesystem. Verification recomputes exact bytes, including
source identity. Output contains aggregate results only.

## Scope and negative findings

Author arrays have 10,500 samples: q 19 components, dq and ddq 18, joint
torque telemetry 12, contact flags 4. The paper specifies a 100 Hz sensor
publishing rate, but these arrays contain no epoch timestamps. The finite
difference q/dq discrepancy cannot be resolved from the files alone,
because filtering, concatenation and alignment may matter.
No independent calibrated shaft torque or contact force is provided.

The kinematic convention follows the author's free-flyer URDF model,
contact frame order FL, FR, RL, RR and `J6[0:3]` linear-row extraction in
the actual code (its docstring conflictingly says 3:6). Local tangent
velocity uses linear then angular components and quaternion xyzw. The
source joint order is the three named revolute joints per leg; this is
the author-model layout, not a separate verification of firmware
channels. Body pose quaternion normalized only within a small numerical
tolerance, with the original norm range reported.

Use a deterministic stride of ten across all records (1,050 configurations).
Construct analytic point-contact geometric Jacobian from exact URDF chains
and cross-check by independent homogeneous FK central differences on the
18-DOF local tangent. Compute P with SVD and independent QR; verify JcP=0,
symmetry/idempotence, applied generalized joint torque projection, and
annihilation of a deterministic synthetic contact vector (not actual
measured force). Reject missing and rank-deficient contacts. Full four-foot
contact yields rank12 and projected actuation map rank6; three-foot rank9
and actuation rank9. Full 12-channel actuation reconstruction is not
observable from the projection alone. Rank is algebraic, not proof of
excitation of all inertial parameters.

Reported contact speed residuals under author conventions are nonzero;
do not assume physical slip or perfect contact, because raw pose,
reported generalized velocity and flags have unresolved timing/coordinate
semantics. Norms of generalized force vectors after projection mix units,
and are supplied merely as numerical diagnostic magnitudes, not energy,
measured torque or physical effort. No full inverse-dynamics regressor,
inertial identification, constraint-consistent dynamics replay, LMI/NLS,
controller, plant or independent hardware verification is claimed.
