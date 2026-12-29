# Wensing effective mass and SEA modal coefficients
Source: Wensing et al., IEEE TRO 2017 DOI 10.1109/TRO.2016.2640183, author proof SHA256 839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4; Eq8, Eq17–20, Fig3/4. Independent transcription and dimensional normalization, not original paper text.
Use reference mass M0=1kg (fixed scale), b=mb/M0, ell=ml/M0, j=I/(r*r*M0), ki=interface stiffness/M0 in 1/s^2, ks=rotational stiffness/(r*r*M0) in 1/s^2. Effective_mass is numerical mass relative to M0. Polynomial in squared mode angular frequency lambda: lambda^2 - sea_b*lambda + sea_c = 0. Stable roots and square root evaluation are performed in deterministic host adapter; the compiler does not create a new ODE solver.
mass_sum = b*j + ell*j + b*ell
effective_mass = mass_sum/(b+j)
rigid_freq_sq = ki/effective_mass
sea_a = j*b*ell
sea_b = (ks*mass_sum+j*ki*b)/sea_a
sea_c = ks*ki*(b+j)/sea_a
Domain restricted to positive bounded physical parameters; no damping, nonlinear contact, real drive or hardware claim. Printed rigid 79.7Hz differs from source parameter calculation 79.880625Hz; reported source parameters are explicitly approximate. Printed low SEA frequency 13.5Hz at ks=70 reproduces as 13.474207Hz. The source witness's initial ±0.1Hz rigid gate failed and remains a negative finding.
