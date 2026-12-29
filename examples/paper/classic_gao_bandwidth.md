# Gao 2003 LADRC Example 4.1, old-state Euler component
Exact source PDF SHA256 c0c5c00c4618ad30c16d5a1b217e4089aa1a1176638a82ed44c5e1821b1ee030, page 7, Eq 4.5–4.10 and Example 4.1. Independent transcription. Position normalized to unit reference displacement; z1 dimensionless, z2 1/s, z3 1/s^2, measured y and reference r dimensionless. Source b0=40 normalized acceleration/V, observer bandwidth 40 rad/s, controller bandwidth 150 rad/s. Source ode1 step and measured sample both 1ms; simultaneous old-state implementation assumption, no source saturation policy asserted.
error = y-z1
voltage = (kp*(r-z1)-kd*z2-z3)/b0
z1_next = z1 + period_s*(z2+beta1*error)
z2_next = z2 + period_s*(z3+b0*voltage+beta2*error)
z3_next = z3 + period_s*beta3*error
Command and residual state updates do not establish plant stability, robustness, bandwidth or hardware performance. Synthetic comparison and counterexample retained separately; paper-level gate blocked by original reference/noise details and damping interpretation. Unclipped command only; no hardware adapter.
