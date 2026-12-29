# Gao et al. IROS 2017 joint friction model, independent transcription
Original first-author PDF SHA-256 bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313, printed pp3030–3031 Tables I–II and Eq16.
Inputs: actual joint velocity in degree/s, temperature in degree C, absolute load normalized to permille of rated output torque. Signed friction is torque demand to overcome friction. Zero sign is an adapter convention (not a static breakaway model). Adapter computes sgn_v, abs_load, load_exp=exp(-abs(v)/2.585), visc_factor=-expm1(-abs(v)/(12.32+3.125*T)). Permille is dimensionless scaled numeric, not Nm.
visc_amplitude = fv0 + fvT*temperature_c
load_part = (k_c + k_s*load_exp)*abs_load
friction_norm = sgn_v*(fc + load_part + visc_amplitude*visc_factor)
No extrapolation above 40C, below 14C, above 100deg/s or 480 permille load in this fixture. Actual SI output scale is an externally supplied rated output torque, not inferred from motor torque constant.
