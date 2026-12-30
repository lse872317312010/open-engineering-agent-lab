# De Luca 2006 Eq20–25 scalar passivity witness

Exact original authorized PDF SHA af39f2424cf90ab87cebc397d0f8c6c6954b5feb2f98eac0bb3d4f08b3f424db,
p1627. The visible printed condition below Eq24 uses Dθ, not its inverse. Substituting Eq23 in
Eq21 gives the shaped motor equation. In the gravity-free scalar case and zero desired angle/torque,
take storage E = ½ Bθ θdot² + ½ M qdot² + ½ K(θ−q)² + ½ Kθ θ².
Let v=θdot, z=θdot−qdot; differentiation gives
Edot=−Dθ v²−(Ds−D)vz−D z² (no external input). The quadratic is PSD iff
D Dθ ≥ (Ds−D)²/4, assuming positive Dθ. This is the scalar Schur complement of the
dissipation matrix, distinct from the numerical reading of the printed condition.
The printed product has different SI dimensions, so its "pass" is only a numerical
interpretation of the printed values, not a dimensionally valid physical criterion.

Native RK4 evaluates physical Eq20/21 with Eq23 torque, independently compared to exact
state transition from shaped Eq20/23 and integrated storage dissipation. Source K range
10–15 kNm/rad; B=.04/Bθ=.02/M=.2 kg m², Kθ=20 Nm/rad, damping examples and initial
velocity coordinate norm .1 rad/s are declared illustrative, not author's DLR hardware.
No contact, no gravity, no sampled controller/quantization/filters, no actual collision
or reaction replay. The first counterexample admits literal numerical condition
but increases this storage transiently; final storage is lower, so not proof of
instability. The converse passes PSD, is monotone in this experiment, but fails
literal arithmetic. Matched damping is positive control. This verifies the scoped energy
calculation, not all possible storage functions or full passivity of a real robot.
No claim of author error, safety, physical hardware, or full original reproduction.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_deluca_passivity \
  --source-pdf "$OEAL_DELUCA_PDF" --out deluca-passivity.json
```
