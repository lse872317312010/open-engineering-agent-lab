# Reviewed technical transcription: Kang and Choi, Energies 2026, DOI 10.3390/en19153621

The following scalar arithmetic is independently typed from Eqs. 1, 3,
7, 9–14 and 24. Anchor selection and pressure clipping are external
scalar branches; the model does not implement a physical current controller.
Source PDF and author supplemental script identities are pinned separately.

qL = torque / (kt * (flux + deltaL * dL))
vdL = rs * dL - w * lq * qL
vqL = rs * qL + w * (flux + ld * dL)
util = (vdL * vdL + vqL * vqL) / (vm * vm)
kw = w * w / (w * w + wc2)
kvRaw = (util - u0sq) / (1 - u0sq)
mu = 1 - (1 - kw) * (1 - kv)
dRaw = (1 - mu) * dL + mu * dH
qRaw = torque / (kt * (flux + deltaL * dRaw))

Anchor endpoint and piecewise equations (14–23) use offline square roots.
No-MTPV flag Tv=0 must not be used as a divisor. Eq. 27 applies full steady
voltage and current constraints, projection and torque consistency.
The source paper's Model A/B/C static table is simulation, not measured data.
