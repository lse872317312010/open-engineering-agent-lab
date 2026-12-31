# Wang VFS Eq19–21 matched ripple comparison

Original fixed DOI 10.3390/wevj14030064, WEVJ 14(3), 64 (2023).
Official indexed publisher VOR https://www.mdpi.com/2032-6653/14/3/64,
CC BY 4.0. Rechecked §3.2 Eqs 14–21 and Fig4/5 prose, Table1.
Earlier source-exact 18-page 17,731,277 B VOR SHA
3b61ef19b226a8c0eee42d05bcf25294a0c92ad8172b8d94fff0e783a90883f5
is historical; actual PDF bytes not present at this run. No new
source raster acquisition or original numerical curve comparison.

Source Fig4: 8000 rpm, m=.88 and 1 at 5 kHz. Fig5: m=1 at 4 and
8 kHz. Prose places phase A ripple peaks in sectors II/V. Conditional
standard voltage-vector sector numbering [0,60), [60,120), etc.
Source 540 V is rated voltage, not measured bus: explicitly adopted
as prior 540 V bus proxy. Modulation normalization is not established,
here m=|stationary command|/(540/sqrt(3)). Command held constant in
a whole carrier, no author control trajectory, balanced centered
ordinary SVPWM. Four source setting pairs and 36 discrete test angles
each; strict interior/distinct duty fixture guards may refuse ties
or rail endpoints, including m=1 at sector midpoint. Do not nudge
degenerate conditions or infer hardware infeasibility.

Matched same native initial conditions and identical substep times
with switched stationary voltage and its held average, using inherited
OEAL PMSM RK4. Difference equation follows stator linear voltage
equations: L d(delta_i)/dt = delta_u - R delta_i (same rotor, same
PM, same initial currents). Complex stationary reference via analytic
finite-R recurrence, both half carriers continuous. Phase A real
component as source Eq14 amplitude convention. Native pair vs independent
exact delta across every accepted substep; no full controller or
mechanical trajectory. Eq19 omits R and uses integral of voltage
difference; compare maximum sample deviation from exact finite-R,
with bound (1-exp(-Rt/L))*max historical absolute undamped ripple.
Source Eq20 first two prefix endpoints compared with complete aligned
half-carrier sample maximum. Eq21 defines A0/A1 but maximum references
unbound A3/A4; no literal value, only separately named first-two alignment
under our physical switching word. Exact nonzero finite-R half/full
endpoints and carried peak retained, no forced reset. Same-mean
voltage is not identical endpoint. Unit period sampling includes each
switch segment and 16 native RK4 substeps; peak sample is not a certified
continuous maximum nor source FFT/THD. Alternate initial currents/rotor
offset check same-input linear cancellation, not source startup.

Compare m=.88/1 only on common admitted angles; no source figure
curve estimate from differing masks. Both R=0 and R>0 within-carrier
peak comparisons use the same input and sample aperture, not THD.

Earlier Fig13, Fig18 source cases and cd/cd3/cd4 controller, switching
budget and harmonics sweeps remain unchanged. This is a within-carrier
Eq19 approximation/metric witness, not full original experiment,
controller acceptance, loss estimate or hardware validation.
