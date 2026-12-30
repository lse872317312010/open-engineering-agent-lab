# Gao et al. Eq.10–12 bidirectional friction identification (classic 6.2)

Exact first-author PDF, [DOI 10.1109/IROS.2017.8206141](https://doi.org/10.1109/IROS.2017.8206141),
IROS 2017 pp.3027–3032, source SHA-256
`bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313`.
[Author source](https://liminggao.weebly.com/uploads/1/0/6/4/106416223/a_friction_model_with_velocity_temperature_and_load_torque_effects_for_collaborative_industrial_robot_joints.pdf).
Printed pp.3030–3031 Eq.10–12, Eq.16, Tables I/II. Previous evidence
verified Eq16 constitutive/closed-loop speed and source Fig5 sensitivity;
this case specifically tests the paired measurement method under stated
assumptions, rather than re-running the same friction curves.

The source load experiment locks other joints, drives joint 4 at equal
opposite constant speeds over ±100°, holds temperature at 25°C and uses
a 5 kg payload. Under zero acceleration and vanishing coupling, Eq.10–12
gives gravity=(motor torque+ + motor torque−)/2 and positive friction
=(motor torque+ − motor torque−)/2 at the *same physical position*.
The source exact output torque normalization/rated joint, geometry and
payload moment arm, original speeds paired sample-by-sample, and actual
controller dynamics are not given. A 5 kg payload does not determine
load torque without geometry. We use explicitly synthetic rated
output 100 Nm, inertia .2 kg m², normalized gravity G=450 sin(q) ‰,
source Table I/II coefficients, baseline 50°/s, and an assumed
continuous-time gravity-feedforward PI velocity loop with
Kp=500 ‰/(rad/s), Ki=1500 ‰/rad. These do not represent the
actual author arm or controller. The ideal constrained fixture
deliberately chooses motor torque balancing gravity and friction
at constant velocity; it is a source-assumption mathematical witness,
not a practical controller.

The source explains load torque includes gravity, inertia, coupling
and payload. The new scalar native plant retains gravity and inertia.
All torques normalized to permille of assumed rated output. The source
Eq.16 sliding friction is `F = sgn(v)*(base(v,T)+coef(v)*abs(L))`.
For given motor effort U, load L obeys `U=L+F`, so solve Monotonic
piecewise inverse directly:
`z=U-sign(v)*base; L=z/(1+sign(v)*coef*sign(z))`.
Reference fixed-point iteration L←U−F(L) contracts because |coef|<.144.
Native OEAL RK4 integrates joint angle, speed, velocity integral
with 1 ms step. Independent DOP853 uses fixed-point load inversion
and the same declared physical equations; the separate source
compiled `classic_gao` calculation evaluates friction at each
recorded state. Neither oracle asserts the author's original
multibody plant. Exact source fixture domain |v|<=100°/s, 14–40°C,
|L|<=480‰ is enforced by compiled adapter for recorded quantities.
Each traverse stops on first numerical crossing of ±100°, with
about .05° maximum endpoint overrun from fixed step; pair evaluations use
only central ±80° and do not use overrun.

For paired positive/negative data interpolate motor effort, actual
load, signed friction and measured speed onto 161 common angle
points. Source estimates Ghat=(U+ + U−)/2 and Fhat=(U+ − U−)/2.
Independently decompose Ghat=(L+ + L−)/2+(F+ + F−)/2 and
Fhat=(F+ − F−)/2+(L+ − L−)/2. The latter differential total load
is inertia contamination only under equal physical position and
same gravity; angle registration error also contaminates it.
Reference gravity is synthetic G(q), friction is source Eq16
at +50°/s, 25°C and gravity-only load. Negative conditions
explicitly vary source assumptions: reverse move commanded 55°/s;
reverse temperature changes to 35°C; negative position registration
offset +5°; positive reference moves at 50+20 sin(2*pi*t)°/s,
with inertia and speed mismatch. These are conditional diagnostics,
not source nonlinear friction outside steady motion; no stiction or
reversal is modeled. Source law applied quasistatically in accelerating
negative case; actual friction dynamics not inferred.

## Actual conditional results

7 traverses, 27,622 native steps; 6×161 paired positions. Maximum
actual load 450.542‰ and speed 68.432°/s remain in source adapter range.
Independent DOP853 maximum angle/speed/integrator numeric differences
1.288e-9 rad / 3.341e-7 rad/s / 1.932e-6 ‰, respectively.
Independent fixed-point load inversion and torque balance maxima
1.137e-13‰; compiled Eq.16 friction maximum difference 5.685e-14‰.
Pair decomposition max discrepancy 1.137e-13‰. The ideal
source-assumption constrained ±50°/s at 25°C yields gravity/friction
RMS errors 3.681e-14/6.233e-13‰. Under the actual native PI surrogate,
symmetric commands still produce measured direction-speed mismatch
1.528°/s; gravity/friction RMS 1.437/.931‰. For the negative
conditions (gravity/friction RMS in ‰):
- reverse speed 55°/s: 4.693 / 4.741;
- reverse temperature 35°C: 15.039 / 14.826;
- reverse position misregistration +5°: 14.939 / 14.309,
  differential total load RMS 14.677‰ versus paired friction
  deviation alone 1.962‰;
- varying speed plus inertia: 10.833 / 10.858,
  direction-speed mismatch 12.098°/s, differential total load
  RMS 1.331‰.

The test demonstrates why the pairing assumption needs actual
measured speed, temperature, position synchronization and inertial
load controls; neither low source model algebra error nor source
reported fit statistics identify a mismatched real acquisition.
No author Table III dataset, raw current/torque calibration,
7-axis dynamics/geometry or independent hardware result is available.

Reproduce using authorized original PDF (SciPy required for
independent adaptive check):
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_gao_paired_identification \
  --source-pdf "$OEAL_GAO_PDF" --out gao-paired-identification.json
OEAL_GAO_PDF="$OEAL_GAO_PDF" PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 \
  python -m unittest discover -s tests -p test_classic_gao_paired_identification.py -v
```
No full original publication or hardware acceptance.
