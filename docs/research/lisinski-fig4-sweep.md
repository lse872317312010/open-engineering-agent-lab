# Lisiński Fig4/Table5 position sweep: explicit conditional trajectory gate

Exact CC BY 4.0 VOR DOI 10.2478/pead-2026-0032, PDF SHA-256
fa09f6e63b82cd59c5b09880145f0c473f99b3f9e667d9557cd9636279e3d4af
(14,562,312 bytes). The exact PDF page 11 (printed page486) Fig4 maps left
(a) hybrid CCS, right (b) full CCS. Axes 0–6 s; initial interval approximately
0–0.5 s quiet; inset windows 0.5–1.5, 5.5–6 s; displayed late motor speed
approximately ±4 rad/s at the fast end. Source text says amplitude 0.5
without units and frequency 2–10 Hz; literal 0.5 rad sinusoidal displacement
would imply late speed 31.416 rad/s. No source trajectory/phase/units
inferred from the raster. This is a source discrepancy/ambiguity, not an
author error judgment. No source pixels or original waveform redistributed.

Two independent amplitude hypotheses fixed before running: literal 0.5 rad,
and display-speed-bound 4/(2π·10)=0.06366198 rad (not recovered author command).
Assume 0.5 s idle then linear instantaneous frequency 2→10 Hz over 5.5 s,
cosine offset starting from zero speed; compare sine phase at nominal inertia
only. No amplitude, gains or phase tuned to Table5. Source exact Table1/4
gains and limits: full current PI .2386/82.6772, speed PI 1.18/8.3333,
position PI 150/8.3333 (hybrid200/8.3333), R=1.05Ω,L=12.7mH,p=3,
flux=.2544 Wb, J=.0072/.0177/.0313 kg m², B=.014, VSI gain100,
±5 A and ±50 rad/s reference limits; 10kHz. Full current PI normalized voltage
scale100 primary (scale1 alternative), decoupling from source electrical
model, conditional antiwindup. Hybrid uses existing causal held-k1 PVVS
(with held-k2-old candidate alternative). No FF and nominal inverse-model
FF hypotheses: speed feedforward = desired speed and torque feedforward
=(Jnom·desired acceleration+B·desired speed)/rounded Kt, unknown source
gain/units, no FGM, disturbance observer, PWM switch model, mechanical
resonance, backlash, measurement noise or author firmware simulation.
All branches old voltage hold for one tick, no source integrator/clock claim.

Finite roster: display amplitude three inertias and two controllers, nominal
no-FF and literal amplitude, alternate current gain and candidate epoch,
alternate phase and RK4 substep refinement; explicitly no parameter fit.
Native OEAL RHS RK4, scalar independent reference local refined check every
100 ticks, independent hybrid cost parity every100. Current reference,
speed reference and physical voltage are bounded separately; actual
excursions counted, 15A/100rad/s conditional state guard is not author
protection. Stop records not padded, no full-window conclusion if stopped.

Metrics: Eq28 discrete left-sample ISE total, first/last1s; conditional
10 non-overlapping 20ms windows only where reference speed and acceleration
have the same sign (no reversal), evenly indexed across eligible windows.
The source instead describes constant-acceleration intervals; this same-sign
selection neither establishes constant acceleration nor recovers source epochs.
The printed Table 5 ISE label is `rad·s⁻²`, whereas the Eq.28 squared
position-error time integral has units `rad²·s` as calculated here. Preserve
both labels without inferring an author error or converting the printed values.
Eq.29 inertia-sensitivity ratios have not been independently reproduced.
The source's actual selected acceleration epochs and raw samples are missing,
so this is not Table5 numerical reproduction. Source full/hybrid targets:
ISE [1.6373e−5,1.3125e−5], first [1.226e−6,1.266e−6], last
[4.360e−6,3.328e−6]; current ripple [0.6489,0.4387]A and speed ripple
[0.3595,0.2996]rad/s. Ratios are comparison anchors only, not pass criteria.
Full scientific and independent hardware acceptance remain false.

Run private exact source:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.lisinski_fig4_sweep \
 /local/article.pdf --out /local/fresh-result.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.lisinski_fig4_sweep \
 /local/article.pdf --out /local/fresh-result.json --verify-only
OEAL_LISINSKI_SWEEP_RESULT=/local/fresh-result.json PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_lisinski_fig4_sweep.py
```
Exclusive atomic result path and exact code/source pins; verify-only reruns
the bounded independent simulation then compares the exact result bytes.

## Actual finite result

16/16 completed conditional cases, 960,000 controller periods and 1,080,000
native RK4 steps. Nominal display-bound full/hybrid ISE 5.35785834e−8 /
7.05261843e−6 rad²s (source 1.6373e−5/1.3125e−5), contrary to source
full/hybrid ordering; current ripple .652303/.811175 A (source
.6489/.4387) and conditional speed ripple 1.22343/1.29560 rad/s
(source .3595/.2996). A similar full current-ripple number alone is not
reproduction: trajectory, epochs and other metrics differ. Nominal no-FF
ISE .00141037/.000895372 and literal 0.5rad ISE 1.10128/1.09840.
At Jmax source reference current limit activates 11,063/13,017 ticks;
full actual iq above 5A on 11,109 ticks; hybrid zero, no guard stop.
Literal amplitude activates speed reference clamp 25,086/29,534 ticks,
current reference clamp 37,971/39,549, hybrid voltage limit338;
actual iq excursions 37,842/6,460 ticks. Gain-scale1 alternative
ISE23.5950, speed clamp47,993 ticks. No actual speed beyond50,
no conditional protection stop; do not conceal the control failure.
All local independent refined max differences [2.093e−10 A,
7.105e−11 A,1.943e−11 rad/s,1.059e−13 rad], cost parity1.777e−15 A².
Two finer RK4 cases retain same metrics within numerical precision.
Exact reviewed aggregate SHA d2626dbe745c9f362db36d20586c0ed6ef3755906648f8604b008025afc897f6.
