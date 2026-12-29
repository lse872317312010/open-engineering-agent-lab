# De Luca 2006 scalar elastic-joint momentum collision observer
Source archive SHA256 af39f2424cf90ab87cebc397d0f8c6c6954b5feb2f98eac0bb3d4f08b3f424db, printed p1627 Eq22 and p1628 gain KI=25/s, sampling 1ms. Independent derived transcription. Observer r=KI*(p-p0-z_int), z_int'=tau_model+r for scalar inertia, measured elastic transmission torque plus damping. Define p_scaled=KI*(p-p0)/(1Nm) and z=KI*z_int/(1Nm), supply tau=full modeled link torque/(1Nm). Under held p_scaled and held tau, exact step gain=1-exp(-KI*h). Old state output as torque normalized to 1 Nm.
residual_norm = p_scaled-z
z_next = z + gain*(p_scaled+tau-z)
Do not use motor command as link torque. Gravity/coriolis terms vanish only in scalar ideal fixture; full robot needs full modeled terms. Fixed-hold projection is not the original author discretization, no collision safety, reaction or hardware acceptance. A threshold comparison is separate from estimator output.
