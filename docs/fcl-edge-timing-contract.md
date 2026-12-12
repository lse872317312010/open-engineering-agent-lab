# FCL timing experiment: register write versus affected edge

Frozen acceptance for an offline A/B, not FPGA RTL or a firmware proposal. No new IR,
controller library, tuning, or hardware settings. Keep a failed result if the guarded
scheduler does not improve a measured quantity. Current-loop PI, SVPWM, transforms and
the dq equations already exist in OEAL. The added comparison contract is clock- and
event-specific, independent of controller selection. [TI SPRACL1B](https://www.ti.com/lit/an/spracl1b/spracl1b.pdf)
motivates sample-to-register timing; the benchmark is not a model or reproduction of
TI's compare hardware, guard, or complete FCL implementation.

## Frozen fixtures and acceptance

- Synthetic 48 V ideal bridge, 200 MHz clock, 100 kHz center-aligned carrier, one sample
  at each 5 µs extremum (assume phase-current and angle acquisition here), fixed
  ADC-to-ready of 240 clocks (1.2 µs). Up-count rises at compare C; down-count falls at
  elapsed clock 1000 − C. Tick 0 is the boundary; the half interval is [0, 1000).
  Allow compare values 20..980 inclusive (therefore at least 40 ticks between opposite
  transitions even across boundaries). This is a fixture constraint, not measured
  dead time, ADC blanking or a hardware setting.
- Fixed-shadow mode stages each valid whole vector for the next boundary. Guarded mode
  does the same and changes this half only if **each changed leg's old and new edge**
  is at least 20 ticks beyond ready. Equality at the guard is accepted; unchanged
  legs must not block a valid update. A stale ADC or angle epoch, invalid compare
  vector, or readiness outside the half writes nothing; valid but too-late vectors
  are deferred as a whole. Inputs are per-half, with at most one result per aperture.
- Before closed-loop interpretation: retain the single-leg lost-edge negative control
  (600 → 160 at up-count ready 240), mirror in down-count elapsed clocks, sweep
  all interior values 4..996 by 4 for both elapsed directions, and use an independent
  per-clock level oracle and duty-area arithmetic. Sweep covers equality at ready
  and guard. Verify independent edge/pole integration, all-leg atomicity, no lost
  pulse for guarded/fixed, and no partial update when one leg is wrong. The sweep
  examines the guarded timing branch alone (the compare-range fence is separate).
- Closed-loop fixtures: zero and ±7000 rpm, 10 pole pairs, Rs = 0.3 Ω,
  Ld = Lq = 0.8 mH, ψf = 3 mWb, initial electrical angle 0.37 rad. Start with
  zero stationary current and equilibrium back-EMF as the initial shadow vector.
  ±7000 rpm tracks ±1 A respectively; zero speed runs both +1 A and +5 A.
  Step at half 60, run 800 half-carriers; Kp = 6 V/A, Ki = 2250 V/(A·s),
  reference limit 8 A, radial voltage ceiling 48/√3 V, tracking 2000 s⁻¹.
  Both variants reuse identical nominal decoupling, PI and zero-age sensor model;
  their subsequently sampled currents can differ. No retuning, angle advance, or
  anti-windup driven by measured volt-seconds in this first isolation.
- Export per-half sample/current, ready, commit at the extrema or guarded commit,
  first differing logical pole level versus unchanged compare, first revised physical
  edge, planned versus active compare, applied leg and line volt-seconds, and reason.
  Track current RMS after the step, elapsed time from sampling to first revised edge
  for the step command, FCL admissions and headroom/range rejections. The synthetic
  output edge is ideal, not a measured gate or winding event. Validate the analytic
  constant stationary voltage SPMSM propagation against independent fine-step dq
  RK4 with maximum complex current discrepancy under 1e-8 A in each run. Keep both
  outputs even if a metric is worse; no pass claim on closed-loop superiority.

Neither output is hardware evidence: no dead time, switching-device behavior, DC
ripple, finite sensor bandwidth, rotor dynamics, min-pulse hardware enforcement,
FPGA compile/STA or PIL/HIL. Closed-loop attribution to a scheduler comes before
an independent 2DOF reference/disturbance A/B or low-rate identification bank swap.
