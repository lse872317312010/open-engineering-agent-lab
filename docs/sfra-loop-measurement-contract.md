# Separate reference tracking from return-ratio measurement

Simulation-only experiment. The declared actuator node is **before** the
computation delay and stationary voltage hold. Applied voltage is a different
node. This is not a TI library implementation or a hardware injection recipe.
See [TI SFRA](https://www.ti.com/lit/ug/spruik4a/spruik4a.pdf) for its published
measurement scope and [MathWorks multiloop margins](https://www.mathworks.com/help/robust/ug/stability-analysis-using-disk-margins.html)
for the distinction between scalar and multiloop claims.

- With reference fixed at zero and injection W at the declared input, save
  controller U, total X = U + W, and measured current Y on the same epoch.
  Recover input-side return matrix L = −U X⁻¹, plant P = Y X⁻¹,
  input sensitivity S = X W⁻¹, and disturbance transfer Y W⁻¹. Separate
  reference trials use Y R⁻¹, never T/(1−T) as the general 2DOF loop.
  A right-side matrix solve applies the indicated order. Two independent runs
  per frequency supply d and q columns while keeping both axes closed.
- Test the frozen exact scalar fixture A=.82, B=.24, Ts=50 µs, feedback
  gains 2.4 and 4 with equal reference transfer. Validate eight coherent tones
  250/500/1000/2000/2500/4000/6000/8000 Hz. Check matching reference but distinct
  recovered return ratios, 2.5 kHz disturbance gains, and analytic unity
  crossings/margins. Independently shift U one logged sample at 2500 Hz;
  unmatched epoch labels must be rejected and an unchecked shift yields 45°
  apparent lag. Copying one mixed d/q run twice must fail the rank gate.
- Spinning PMSM: reuse the existing OEAL sampled PI, model derivative and
  transforms. The fixed-speed linear isotropic perturbation fixture is 48 V,
  Rs=.3 Ω, L=.8 mH nominal, ψ=.003 Wb, 10 pole pairs, 20 kHz. Nominal aligned
  standstill, +7000 rpm/one-sample delay, and −7000 rpm/one-sample delay with
  +30% actual L are separate declared cases. Only the proportional reference
  weight changes (β=1 versus .5); both feedback gains are fixed (Kp=6, Ki=2250).
  Back-EMF equilibrium in the rotating frame is ideal and subtracted.
  Incremental dq commands are rotated at **application** epoch, then held in
  stationary alpha-beta; there is deliberately no extra stale-angle rotation.
- For each tone and direction, repeat at 0.05 and 0.10 (V for actuator, A for
  reference tests), use 1600 discard and 1600 coherent projection samples.
  Reject timing mismatch, noncoherence, clipping/headroom violation, or
  matrix condition number >100 with the declared equal axis scaling. Numerical
  gate: phasor fits ≤1e−5 relative, two-amplitude and analytic transfer
  residual ≤5e−7 absolute, β-only feedback differences ≤5e−7 absolute,
  independent finer dq RK4 witness ≤1e−9 A. Preserve failed results.
- Store complex matrices and analytic differences on the grid, plus
  representative fully stamped 2500 Hz raw records. Scalar margins are for the
  exact toy only, not any diagonal or multiloop margin for the spinning plant.
  No saturation operation, PWM, sensor noise, uncertainty certification, or
  hardware timing. Do not infer a target-drive crossover from this grid.
