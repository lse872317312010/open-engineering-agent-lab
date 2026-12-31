# Frikha six-phase modal port discrimination

Existing DOI 10.3390/en19215286, official indexed publisher VOR
https://www.mdpi.com/1996-1073/19/21/5286 (CC BY 4.0). Rechecked §3.1
Eqs. 1–9, §3.3–3.4, Tables 5, 6, 8 and 13, §5.2 line-voltage
measurement. Prior archived 39-page 28,935,658-byte PDF SHA
04d2556d7154d084057deb616ace7ee94a318fc27bb85b417b5fff997c5eb961
is historical; the current local bytes are absent. No generic oversized
source gate relaxation. Only primary indexed equations/numbers are used.

Two three-phase winding sets are displaced by 30 electrical degrees.
The printed Eq.3/4 matrix has four rows, each block scaled 2/3;
using half that printed matrix gives a conditional amplitude-normalized
balanced subspace. Both printed xy rows rotate with the same pair
orientation as dq, while Eq.5 has opposite xy speed-coupling signs.
Reflecting the y coordinate yields an independent explicitly named
compatible branch (the balanced phase power is three times the
modal voltage-current inner product), not a claim of the author's transform implementation.
A within-set line-to-line measurement map has rank four and cannot
resolve two independent group common-mode components. The actual star
point topology, zero sequence impedances and phase measurement wiring
remain unknown; the six probes in §5.2 are described as line-to-line,
but the exact channel assignment is not established here. The map is
a conditional within-set assignment only.

Table 6 gives R=3 mΩ, Ld=Lq=65 µH, PM flux=.0234 Wb. No measured
Lx/Ly appears there. Table 8 gives x/y Kp=.05, Ki=36, fc=869.82 Hz,
PM=72.49°, GM=15.26 dB, BW=1300.82 Hz, OS=2.09%. Source says the same
controller design procedure as dq, but chosen xy wn and damping are not
explicitly given. The magnitude crossover of the assumed scalar plant
and PI yields L = sqrt(Kp²+(Ki/w)²−R²)/w. Under assumed nearest printed
decimal rounding and nominal phase resistance, this bounds conditional
L. It does not measure physical leakage inductance. Exact exponential
50 µs delay and nominal R cannot match the printed PM within these
bounds. Unknown controller precision, R or delay model may explain
discrepancy; no claim of author error or stability failure.

Two positive phase-domain inductance extensions share the same nominal
dq block and differ only in the conditional xy interval endpoints.
The orthogonal balanced transform plus two neutral components is a
mathematical completion, not the actual winding topology; both use
arbitrarily fixed positive zero-mode inductance value simply to complete the
basis. Their same dq ports and reference spatial RMS cannot determine
transverse inductance or common-mode topology. Table 13 reference pairs
(0,100),(-50,50),(-100,0) A and 500 rpm serve as context; no measured
phase RMS, raw traces or source THD are reconstructed. Unit x-port
voltage response per volt at the source PWM and current-loop periods
(50 and 100 µs, respectively) is a linear sensitivity, not an injected
author command. Eq.5 sign convention is explicit, compared against an
independent real-state RK4 calculation. No dq repeat sweep, controller
reproduction, experimental injection, or original hardware claim.

Run: PYTHONPATH=src:. python -m benchmarks.frikha_modal_ports
