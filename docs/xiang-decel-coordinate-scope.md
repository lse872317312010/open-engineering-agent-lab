# Xiang 2025: Fig12 deceleration display and conditional ratio coordinates

DOI 10.3390/app15052548. Exact CC BY 4.0 VOR 19 pages, 4,471,704B,
SHA256 2799b27617e29d88c50a7c86d107fc6dc8b44cbe13f1149e2d521cc7d8af0d10.
Source §2 describes example 218/220 teeth, ratio109; §7.2 says to reflect
the reducer-side encoder speed to motor-side coordinates. The actual tested
ratio, coordinate assignment of J2/Ks, sampling epoch and reflected gain
remain unconfirmed, despite the example ratio in the source body. §7.2
reports a −180° to +180° sweep, speed constrained to500 RPM, and 500ms
acceleration/deceleration. If linear symmetric ramps actually reach 500rpm,
they alone cover 1500° when interpreted as output speed, but only13.7615°
if 500rpm is motor-side speed with ratio109. The latter ideal trapezoid
takes13.58s for360°. These are conditional kinematics, not author trajectory,
not a contradiction of a speed ceiling that need not be reached.

Fig12 printed p15 (visible vectors only; off-page duplicate objects excluded),
two trace pairs with 420/501 and433/408 segments. Axis ticks 500–1000 at5ms
and300–550rpm. Compare absolute pair separation, not error against target,
motor/reducer label or vibration spectrum. The unsigned result is invariant
to source color swap. Use two predeclared windows [600,800] and[800,950],
disjoint interiors. Original monotone continuous polylines with occasional
vertical segments of measure zero; integrate absolute gap exactly on union
knots with zero-crossing piecewise triangles. Independent graphical
sensitivity envelope uses per-channel ordinate ranges over each cell
expanded ±2.4pt (±1.2pt channel and ±1.2pt axis anchor), ±1.2pt vertical
ink, and axis full-span ±2.4pt. This is conditional display geometry, not
statistical confidence or raw curve reconstruction.

Single→dual inter-port display gap areas 12.614131→4.596244rpm·s and
16.586478→11.775569rpm·s. Graph sensitivity [2.729810,22.926683] versus
[.157042,12.889437], and [8.295690,25.309972] versus[4.890602,19.182027];
both overlap, so neither robust reduction is certified. Multiplying center
gap area by 2π/60 yields conditional absolute relative-angle total variation
only if both speeds actually represent synchronous same-coordinate derivatives.
Not net angle/twist, spring torque or measured energy. No raw vector coordinates
or image exported, no source sampling inferred. No repeated Fig11/13 analysis.

Native coordinate check: if Table1 J2 and Ks are common motor-side quantities,
then physical output-coordinate J2_out=n² J2, Ks_out=n² Ks, θout=θcommon/n,
Tload_out=n Tload_common. Use existing OEAL joint_rhs/rk4, ratio109 as a
source-described example only. Apply separately imposed .02Nm motor and
.01Nm common opposing load from zero initial state, 200×100µs each.
No physical torque constant or author controller inferred. Compare ordinary
ratio-one common model and transformed output model against analytic
common-momentum and forced relative oscillator; work/energy identity at
every endpoint. Transformed coordinates agree to roughly 1e−15; source common
conditional elastic mode221.918996Hz. Alternative treating same printed J2/Ks
as physical output parameters gives93.176147Hz and very different reflected
load velocity with same reflected torque port. This is a distinct conditional
normalization hypothesis, not necessarily wrong source, and the imposed
forcing is not source saturation/actual dynamics. No old free-mode, gain
or step sweeps. 600 native steps; common/transform speed error≤4.23e−6rad/s,
alternative≤1.65e−4rad/s and energy/work differences≤1.69e−10J.
Not a measured frequency, hardware, source controller or original acceptance.

```sh
PYTHONPATH=src:. python -m benchmarks.xiang_decel_coordinate_scope --pdf /authorized/exact.pdf --output /new/result.json
```
