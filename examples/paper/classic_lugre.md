# LuGre derived fixed-clock projection
Source: Canudas de Wit et al., IEEE TAC 40(3) 1995, DOI 10.1109/9.376053.
Printed p420 Eq(1), Eq(3), Eq(4), p421 Table I; original PDF SHA256 f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a.
Independent transcription and ZOH derivation, not original source text.
Normalize deflection z by Z=Fs/sigma0, velocity by Vs and force by Fs. All normalized state and targets remain dimensionless; slope has units 1/s. The adapter calculates physical g, a=abs(v)/g and gain=-expm1(-a*T). If v=0, gain=0 and target=0; otherwise target=sign(v)*g/Z.
slope = drive_rate - lambda_rate*zn
force_n = zn + tau_damp*slope + viscous_ratio*vn
zn_next = zn + gain*(target-zn)
The normalized force is old-state output, state update is simultaneous. The exact held velocity update does not imply correctness during continuous changing velocity. Original Fig6 was solved with variable-step native RK4 independently. This is a generated finite-tick friction component only, not a full plant or author control implementation.
