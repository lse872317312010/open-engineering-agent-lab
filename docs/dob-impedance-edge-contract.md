# Conditional architecture edge: mechanical DOB and link impedance

Simulation-only. This tests whether one link impedance owner is preserved when
compensation is attached at a declared port. It is not a real observer design,
passivity proof, contact safety validation, or sensor recommendation. Background:
[DLR flexible-joint friction observer](https://elib.dlr.de/55742/1/LeTienIROS2008.pdf).
Its controller and sensing assumptions are not reproduced.

## Frozen cases and gates

- Single synthetic link: J=.02 kg·m², B=1.2 N·m·s/rad, commanded K=20 N·m/rad,
  Q(s)=1/(1+.02s), compensation g=.8. Use J*qdd+B*qd+K*q=d_int+d_ext-c;
  positive input assists motion. An externally supplied exact aiding torque is
  an oracle only for assisted cases; no sensorless contact separation.
- Compare none; blind compensation of filtered total; matched exclusion of
  independently supplied contact torque; and subtraction of raw contact torque
  from filtered total. Add matched filters with an explicit 2 ms delay only in
  the contact channel. Total and contact filters start from the same history
  (zero states). The assistance and total estimate are separate, named signals;
  residual-first filtering equals two matched linear filters only with matched
  initialization, transport and signs.
- Run 1 N·m step trials separately at each port. External DC deflection ratio
  to no compensation must stay within 5% of one; internal DC deflection ratio
  must be ≤0.25. Confirm blind same-port non-identifiability: swapping the
  source of an identical disturbance gives identical measured trajectories.
- Independently inject external sinusoids at 1/5/10/20/40 Hz. Compare the **complex**
  admittance ratio to baseline, requiring |H/H0−1| ≤ 0.05 at every declared
  frequency, not just matching DC. Integrate with repo RK4, 100 µs step,
  use [1,2) s for coherent extraction, and compare to exact complex ratios
  of the specified filter (absolute error ≤1e−6). In this test only the matched,
  zero-delay assisted path passes all three gates. Keep rejection cases.
- Port-location witness: reuse `examples/p6-joint.json`, `joint_rhs` and
  `joint_terms` in OEAL's existing two-inertia model. Here `load_nm` is positive
  resisting torque. Separate 20 Hz motor 0.15 N·m and link 0.6 N·m inputs
  from rest; the other input is zero. Compare direct shaft torque with the
  shaft-minus-inertia-and-modeled-link-friction residual using **offline**
  centered finite differences of native link velocity, never load truth as
  a feature. Integrate at 100 µs and 50 µs for 0.4 s; on interior points
  reconstructed vs applied link load must be within 1e−3 N·m. Show the direct
  shaft readout fails this comparison, including the no-contact motor case.
  This validates the modeled equation on those trajectories; no noisy
  derivative, unknown friction, sensor location, or causal observer is validated.

Use the identical impedance gains for every toy branch. Report the evidence as
conditional on model, independent signal, bandwidth and epoch. Do not mark
coupled human/environment stability, unknown same-port disturbance or actual
drive compatibility as verified by this fixture.
