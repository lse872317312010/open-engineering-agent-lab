# Haddadin et al. 2017 survey, pure-force line projection
DOI source exact PDF SHA256 9c77965309d17cb2e4c1a5ae9b6975af47e539fdd86141886f20ea551dcf7d7f, printed p1302 Eq63–64. Independent transcription. Same-frame wrench force f and moment m about link origin. Normalize f to 1N, moment to 1Nm, length to 1m; angle dimensionless. For nonzero pure force, m=r×f and f·m=0. Minimum-distance point r_id=(f×m)/||f||², equal to Eq64 pseudoinverse. The remaining line parallel to f is unobservable without contact surface and direction. No wrench estimation from near-singular joint torques is implied. Synthetic readout 100us; no source timing. Host rejects zero/small force and a nonzero free moment along force; bounds finite.
f_squared = fx**2+fy**2+fz**2
rx = (fy*mz-fz*my)/f_squared
ry = (fz*mx-fx*mz)/f_squared
rz = (fx*my-fy*mx)/f_squared
Independent fixture only. No collision detection/safety guarantee, full robot model, or original experimental acceptance.
