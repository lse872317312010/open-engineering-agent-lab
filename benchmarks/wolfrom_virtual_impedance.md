# Borremans Wolfrom source-scoped rigid virtual impedance

DOI 10.3389/frobt.2026.1793978, exact CC BY4 publisher VOR, 12 pages,
1,838,339 B SHA256
`05742eb7844e30ad05a354fc09d39b0346e6081d3fd43cf32a1ecdace5aa3439`.
The operator provides the previously acquired exact PDF; no download,
source image, raw experimental trace or author executable is included.
This is separate from the existing `frontier_wolfrom_bandwidth` §3 study.

Section 3 Eq6 defines the motor-side friction term. Eq16 reflects it by
gear ratio; Eq21 adds the unreflected friction term to motor torque and
divides load gravity and disturbance by ratio. Eq23 follows only under
exact model knowledge and instantaneous torque. We use existing OEAL
joint RHS and RK4 (exact native code pin). Project native motor/load
momentum onto the rigid generalized coordinate, not simulate finite
shaft stiffness: reflected acceleration is (i*Jm*am+Jl*al)/J, so
internal spring torque cancels. Arbitrary inertia split and residual
spring offset are varied solely for the algebra probe; neither is
identified hardware. The discontinuous source friction is mapped to
the native external load as i*f rather than the native smooth friction
law. The illustrative gravity amplitude 7 Nm is used only in six
algebra inputs to test cancellation; dynamic cases use ideal exact
cancellation, no unknown link parameter.

54 native projection probes vs independent scalar Eq23, with wrong
gear mapping, load sign, friction reflection and missing estimated
disturbance negative branches. Nonzero counts 6,6,4,3 of six. Two
static zero-speed friction cases legitimately equal; when Jd=J the
disturbance term in Eq21 cancels, so three missing-estimate probes
legitimately equal. No author error attributed.

Section 5.2 releases the link at 90 degrees, zero velocity, no
reference drive, Jd=Jhat=1.2445 kg m², Kd=3.2 Nm/rad. Its ideal
'oscillate forever' premise implies zero virtual damping for Eq24;
actual free-release Cd is not specified. The independent continuous
period 3.9183419129 s rounds to printed 3.92 s. Native RK4 2/1ms grids
and interpolated rising zero crossings verify it. The reported
measured 4.00 s is a distinct scalar, 81.658 ms longer than the ideal;
does not round to the theoretical interval. Relative discrepancy using
printed theory is 2.0408%, using exact theory 2.0840%; not evidence of
author error. Copying Cd=3.4 from the separate collision condition
gives analytic damped period 7.4814 s, one rising crossing in 10s,
no measured period; energy decays almost completely. A conditional
1ms net impedance torque hold, with oracle cancellation of actual
friction retained, grows virtual energy 1.2692% over 10s despite
nearly identical period. Exact independent piecewise constant
acceleration recurrence checks that negative. This is not author
firmware or a proof of instability. 90 interpreted as radians refused.

The separate §5.2 virtual test specifies 1Hz, 100Nm external resisting
torque, fixed zero reference, J/Jd=2, Kd=5 and Cd=3.5 (NOT Table II
collision Cd=3.4), Eq25 10s horizon. Here initial q/v zero is a declared
hypothesis. Native 2/1ms grids compared to independent sinusoidal
particular plus homogeneous transient, with ideal continuously known
disturbance port, exact cancellation, unlimited torque/speed/travel.
Steady q amplitude 3.3973 rad, phase +48.34 degrees relative to resisting
torque under declared convention. Transient reaches >6 rad and very
high implied motor rpm; preserve as ideal-model excursions rather than
assert physical feasibility. No source trajectory or force recovery,
no observer error is fabricated. Actual HOSM and simple DOB filters,
discrete update, true friction mismatch, motor power/speed/current
limits, source initial state and raw measurement are unavailable;
cannot reproduce the paper's 9%/5.46% error, instability or virtual
inertia bound, or validate collisions, real-time requirements or safety.

Run from checkout, require exact absolute PDF and fresh result path:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wolfrom_virtual_impedance \
 --source-pdf /authorized/exact/source.pdf --out /private/new.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wolfrom_virtual_impedance \
 --source-pdf /authorized/exact/source.pdf --out /private/new.json --verify-only
OEAL_WOLFROM_IMPEDANCE_PDF=/authorized/exact/source.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_wolfrom_virtual_impedance.py
```
No original full numerical/hardware acceptance, new paper identity, or
physical runtime/CI workflow modification.
