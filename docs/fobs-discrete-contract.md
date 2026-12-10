# FOBS discrete torque-output contract

Scope: corrected first-order Euler mechanical estimator inspired by
[Dursun and Ozcira Ozkilic (2025), §§3.2 and 4](https://doi.org/10.3390/en18040883).
These fixed, synthetic estimator tests do not reproduce the authors' plant,
data, full controller or published performance. No hardware or speed-loop
disturbance cancellation. Compare identical samples on a known uniform clock.
No software/backend substitution; this is a native Python state/transfer check.

## Frozen clock, signs and controls

- Set h = 100 µs, J = 0.0001 kg·m² and positive d as resisting torque. Epoch k
  observes unwrapped mechanical angle y[k]. For Euler, theta[k] uses omega[k−1],
  and omega[k] uses the torque from [t[k−1], t[k]), named u[k−1]. The matched
  scalar posterior d[k] can only be driven by u[k−2] because torque first
  changes speed, then angle. Histories start at zero perturbation.
- Replay 10,000 samples at a = 0.998 with fixed poles defined by 376 rad/s and
  damping 0.707. Use zero torque through k=10, 0.11 N·m until k=399, then
  0.08 + 0.04 cos(0.021 k) N·m. Apply 0.04 N·m external resistance over
  125 <= k < 550 and deterministic 0.00015 sin(0.16 k) rad measurement noise.
- Accept double-precision state vs exact same-pole Q-form peak disagreement
  <= 1e-8 N·m. A deliberately early one-tick torque must disagree by more than
  0.0005 N·m. Audit the state-to-transfer algebra at complex test frequencies,
  as well as the sample-by-sample comparison.
- For the independent no-load saturation example set B=0 and zero initial
  perturbation relative to 6,000 rpm. Request +0.12 N·m at 10 ms, cap the torque
  command at 0.08 N·m, and use a 500 Hz first-order actuator. Integrate its
  mean over each completed interval before running the Euler speed update.
  At the interval boundary compare unlimited request, capped request,
  achieved interval-end sample, achieved interval mean, and mean with +10%
  torque scale error. The mean is a synthetic causal information control,
  not claimed to be available in firmware.
- Accept unlimited-request steady estimate +0.04 N·m within 1e-7, with
  innovation below 1e-8 rad in the final 10 ms. The noiseless interval-mean
  control must stay within 1e-8 N·m and within 1e-11 rad innovation. The capped
  request and end-sample variants must still show nonzero transient bias.
  The +10% torque-model variant must end at false +0.008 N·m within 1e-7.
- As a structural negative control, replay the same commanded torque against
  two plants: (A) limited achieved torque and no load; (B) requested torque
  achieved and load equal to the missing torque. Angle evidence must agree
  within 2e-12 rad; command-only estimates must agree within 1e-8 N·m.
  Do not give the estimated load channel or a future torque sample to any
  estimator. Compare achieved-torque-input estimates only after the interval.
- Keep raw per-epoch CSV, stable JSON metrics and frozen thresholds. A numerical
  equality result certifies only the linear, fixed-epoch disturbance output
  for a shared y/u history. It does not rank noise/latency of arbitrary PLL
  or DOB implementations, show equivalence of speed/angle outputs, establish
  timing for asynchronous encoders, or endorse implementing a high-order
  recurrence in low-precision firmware.
