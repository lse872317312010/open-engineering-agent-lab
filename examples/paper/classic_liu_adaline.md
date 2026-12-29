# Liu et al 2011 two-operating-point stationary estimator algebra
DOI 10.1109/TIE.2010.2054055, institution accepted-manuscript PDF SHA256 e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5, Eq5 and App A.7–A.13. Independent transcription of algebraic steady fixed points, not the original learned Adaline update. Data0 id=0, Data1 id≠0; same electrical speed omega and parameters assumed (non-salient, neglect flux change). Measured dq voltages u and currents i, SI V/A/rad/s, rad dimensionless. In A.8–A.9 eliminate flux only if speeds equal. Host rejects zero and weak denominators, explicitly chooses a synthetic lower |D|=.05 A and |id1|≥.05 A test guard; not a source threshold. The source d-inductance branch A.13 uses omega*id1, whereas Fig14(b) labels omega*iq1; retained separate negative source branch in evidence, not adopted. Synthetic 83.3us pairing clock.
I = iq1+id1**2/iq1
U = ud1*id1/iq1+uq1
D = iq0-I
r_est = (uq0-U)/D
lq0 = -ud0/(omega*iq0)
ld = (uq1-uq0-r_est*(iq1-iq0))/(omega*id1)
psi = (uq0-r_est*iq0)/omega
This is a restricted direct algebraic comparator, not implementation of original network, controller, actual speed variation or time-varying flux and inductance. No source measured performance or hardware acceptance.
