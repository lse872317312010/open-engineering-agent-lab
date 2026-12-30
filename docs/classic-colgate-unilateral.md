# Colgate/Brown source-clock unilateral wall with passive surrogate (classic 8.7)

Exact author PDF: [DOI 10.1109/ROBOT.1994.351077](https://doi.org/10.1109/ROBOT.1994.351077),
SHA-256 `7d49a321b762d768ce32530d3a62813fcbbdb9b18e31ae7631dbcf0d050c0ee2`.
Eq.2/4/5/6 and source section 5 experimental setup/Fig.3–4. Previous
native evidence covered isolated bilateral wall, clock/quantization
tests, and prescribed closed paths; previous Fig.4 evidence recovered
graphical empirical Z-width markers. This new scope tests unilateral
contact **coupled to a passive mechanical impedance surrogate**, not
the author's human interaction, not a repeated bilateral-only metric.

The paper uses physical external damper approximately .22 Nm s/rad
(engaged/disengaged), source clocks 1 kHz / 100 Hz, 8000 / 900000
counts/revolution, first-order 30 Hz filtering / none; all 16 source
configuration combinations are included. Internal/disengaged damping,
inertia, human dynamics, source Fig.3 K/B and actual controller's
contact gating details are not identified. Declared conditions:
K=200 Nm/rad, B=.1 Nm s/rad, assumed internal b=.02 Nm s/rad for
both damper states; physical modeled b=.24/.02 with source external
.22/0. Effective inertia J=.002 kg m², passive anchored surrogate
K_h=20 Nm/rad, b_h=.04 Nm s/rad, fixed angle anchor .02 rad,
initial angle -.02 rad, speed zero, 2 s. These are engineering fixture
values, no inference about the original subject/device. No active
force input after initialization. This is rotary coordinate geometry,
not source lever-arm translation or actual human simulation.

Encoder uses nearest count (a declared quantizer interpretation),
q=Delta*floor(x/Delta+.5). Backward velocity and first-order filtered
form follow Eq.2/5, tau=1/(2*pi*30) for the filter, so a one-count
increment Delta/(T+tau) and analog-time-constant backward mapping
are used. At q>0, the position gate returns -Kq-B*vhat; otherwise
zero. An explicit compression-only alternative additionally clamps
positive torque to zero when leaving wall. The source does not
identify the exact unilateral gate or quantizer rounding policy.
The existing OEAL compiled Eq.2 model independently checks raw
unfiltered torque before gate/filter. The actual controller's filtered
or hybrid behavior is not claimed covered by that compiled model.

Native RK4 integrates J*xdd=u-(b_physical+b_h)*xdot-K_h*(x-anchor),
with exact held u and accrued dissipated mechanical energy. Independent
analytical damped oscillator solution uses the same sampled force,
and a second independent closed-loop exact recurrence recomputes
quantized feedback. Its force/filter arithmetic uses independent
difference form. Energy balance on physical kinetic plus anchored
spring energy and viscous dissipation is verified against held virtual
work. The diagnostic max excess W_virtual+Delta(K*max(x,0)^2/2)
minus accumulated **physical** damping dissipation excludes the
surrogate damping (whose energy is separately included in mechanical
balance); positive excess in a declared trajectory is a candidate
energy-injection witness, not a universal passivity proof. Eq.4/6
screen is explicitly ideal *inside wall*, unquantized, not sufficient
for all contact switching or human dynamics. External-only margin
uses .22 or 0, not actual total damping. Native trial stops if native
or independent sampled encoder magnitude exceeds the existing
compiled fixture bound 1 rad; this is an arbitrary numerical scope
guard, not a device travel limit or safety criterion. Missing tail
metrics are null for stopped trials.

## Actual conditional results

21 cases, 25,068 control ticks and 436,288 native RK4 substeps.
All source 16 configurations plus five explicit compression gating,
unquantized, negative virtual damping, and finer-grid conditions.
At 8000 cpr / 1 ms the one-count finite-difference increment is
.785398 rad/s (45 degrees/s); filter tau=.005305 s gives about
.1246 rad/s at one count. For engaged, 1 ms, no filter, tail
position p-p is .251366 mrad at 8000 cpr vs .002802 mrad at
900000 cpr; unquantized tail is zero at reported precision.
The 900000-cpr position gate allows one positive (pulling) torque tick;
compressive clip permits zero, tail p-p .001323 mrad. This is a
conditional operator interpretation sensitivity.

Without the external damper at 1 ms, both unfiltered cases remain
bounded despite negative ideal in-wall passivity margin. Filtering
improves the ideal margin but does not make it positive, and gives
candidate energy excess .064837/.055372 J in the two disengaged
quantized fixtures, not a general claim filter is destabilizing.
All four 100 Hz disengaged cases reach the declared 1 rad scope
guard at .17 s; no final-window values. At 100 Hz engaged, all four
finish with tail p-p 40.183–45.961 mrad and candidate positive
port-energy excess .512–.528 J. Thus empirical gross stability,
small-tail oscillations, and energy behavior are separate metrics;
no original Fig.3 stable/unstable recreation. Negative B branch
at 1 ms/8000cpr/engaged also shows .757634 mrad tail vs positive B
.251366 mrad despite equal unfiltered ideal margin.

All numerical same-input independent maxima angle 2.625e-7 rad
and speed 3.221e-5 rad/s, raw compiled Eq.2 max 2.85e-14 Nm.
Worst mechanical energy balance error 1.058e-5 J. Center 1ms
case tail p-p .251366179 mrad versus .251366179 finer substeps.
Center 10ms engaged 8000 cpr unfiltered, energy balance error
1.058e-5→6.534e-7 J at 32 rather than 16 substeps; tail p-p
.042675940→.042675932 rad. Independent closed-loop trajectory
differences are separately preserved, not inferred from exactness
of the same-input model.

Reproduce using authorized exact PDF:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_colgate_unilateral \
  --source-pdf "$OEAL_COLGATE_PDF" --out colgate-unilateral.json
OEAL_COLGATE_PDF="$OEAL_COLGATE_PDF" PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 \
  python -m unittest discover -s tests -p test_classic_colgate_unilateral.py -v
```
Actual manipulator inertia, internal damping, human interaction,
actuator/sensor dynamics, contact operator and raw experimental
trajectories remain unavailable. No complete original publication
or hardware validation and no claim human operator instability.
