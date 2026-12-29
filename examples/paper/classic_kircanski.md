# Kircanski & Goldenberg 1997 harmonic joint, two scoped diagnostic projections
Exact paper SHA256 8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6. Printed pages 234 and 238, Eq22–24/29; N=50, nprime=(N+1)/N. Independent transcription. F-end grounded source reduced coordinates, rad treated dimensionless; speed rad/s, torque normalized to 1 Nm. Sensor torque is flexspline torque, distinct from physical C-end output torque.
torsion = rotor_angle/N-nprime*load_angle
torsion_rate = rotor_speed/N-nprime*load_speed
motor_torque = sensor_tau/N
load_torque = nprime*sensor_tau
The port map is not a dynamics model. For the restrained Eq29 only, q=rotor_angle/N with load fixed, signed friction selected by physical direction according to Eq4 prose. Source calls coefficients SI. Host supplies coherent exp_factor=exp(-25*q*q), friction_signed=+0.4 or -0.4. Only literal diagnostic near observed angle range (absolute q <=0.005rad); zero velocity is not specified. Source soft-windup coefficients produce negative origin tangent. Fig11 positive measured joint stiffness and Fig12 torque differ; neither a fit nor an admitted nonlinear plant.
elastic = a1*q**3+a2*q-ksw*exp_factor*q
torque = elastic+friction_signed
The source Eq8 outside limit says sign(x), not a*sign(x); and Eq27 reflected viscous term prints N*Bm while Eq26/declared coordinate rescaling gives N**2*Bm. These differences are retained, not silently corrected or asserted to reflect original code. No paper-level or hardware acceptance.
