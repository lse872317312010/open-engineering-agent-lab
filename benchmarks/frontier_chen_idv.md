# Chen et al. IDV-IMPVC-AFFRLS: source duty and held-vector audit

Wang Chen, Mengke Xiong, Xiaojie Zhou and Wen Sun, "Improved Dual-Vector
Incremental Model Predictive Voltage Control with Adaptive Parameter
Identification for Permanent Magnet Synchronous Motor Drives", Actuators 15(9),
495, 20 September 2026. [DOI 10.3390/act15090495](https://doi.org/10.3390/act15090495).
Exact 23-page publisher PDF, CC BY 4.0, 9,401,737 bytes SHA-256
`db0205c622f38e200e6bc45a1e5f9240a4309661074d3b4bbef22f117bd0f3c9`.
Public source:
https://mdpi-res.com/d_attachment/actuators/actuators-15-00495/article_deploy/actuators-15-00495.pdf
No original waveform, source image, source PDF or author software packaged.

## Source tables and scope

PDF Table 1 binds all twelve 30-degree sector candidate sets. Six basic
active voltage vectors, six half-duty virtual midpoint vectors, two zeros.
Table 2: 24 V bus, 5 pole pairs, .17 Ω, .27 mH, .00735 Wb, .000029 kg m²,
66.67 µs sample. Source 1500 rpm, 0.5 N m. Table 3 reports conventional
MPCC/MPVC results from **simulation** (torque ripple .04/.05 N m, THD
7.08/7.18%). Table 4 reports six conditions of the **hardware experiment**,
nominal baseline MPVC and IDV-IMPVC torque .10→.04 N m, THD 16.57→8.45%,
d ripple .45→.2 A; model-only double flux IDV-IMPVC .04/8.97/.2; double
controller R/L yields MPVC .18/31.98/.9, IDV-IMPVC .12/31.80/.87,
AFFRLS .04/9.15/.3. Actual plant unchanged in source mismatch tests.
The source scope is not ours: no raw sample logs or original AFFRLS/FOC
implementation. Table 4 values extracted from exact PDF, not reproduced
measurements. Table 3 simulation and Table 4 hardware are not conflated.

## Independent duty and incremental-model confirmation

Eq11 prints arctan(beta/alpha), but Table 1 requires a full circle. Direct
literal ratio yields wrong sectors for half the 2,880 offset angle/radius
probes (1,440). At alpha=0 it is undefined; atan2 is explicit alternative,
zero magnitude rejected. Eq14 minimizes diagonal surrogate
(g1*d1²+g2*d2²)/2, so Eq18 indeed solves that constrained scalar objective
(with positive total cost). But actual mean-vector residual includes cross
term 2*d1*d2*(v_ref-v1) dot (v_ref-v2). The source duty is not the general
Euclidean nearest point on the segment. Compare independently analytic
projection on same pair and all three sector pairs. Across eight radii
1,3,6,9,12,14,16,18 V and 360 off-grid phases (not uniformly distributed
voltage-domain probability), all 2,880 source duties incur larger error
than true same-pair projection. 156 mean-vector costs are worse than first
single candidate. 54 of those at radii9/12 V are within guaranteed linear
24/sqrt(3) circle; not solely infeasible outside hexagon. A 9V reference
[8.045277,-4.034045] V chooses pair12/1; squared error single24.01599,
source duty25.49450, true same-pair projection23.73609 V². Source duty
.768112 vs true .933868. Other cases improve squared error over single
up to35.1965 V²; no global rejection of source method or author results.
Surrogate independent agreement ~5.33e-15; cross-term reconstruction
~2.13e-14 V². This is geometric model evaluation, not current THD.

Eq7 flux cancellation is conditional on equal speed. From Eq4/6 complex
dq voltage difference, omitted term j*Δω*(L*i_previous+ψ) vanishes at
Δω=0. Conditional exact source coefficient calculations show .0079636 V
error for Δω=1 rad/s, .0796357 V at ±10 rad/s, corrected identity near
1e-15 V. This uses source Euler recurrence, not a hidden author speed
trace. Do not remove PM flux when speed changes without a stated
approximation. AFFRLS forgetting law parameters/epoch and original
estimator conditions are not inferred or implemented.

## Native physical voltage hold witness

Fixed speed 1500 rpm, ideal torque-equilibrium iq=.5/(1.5*p*ψ)=9.070295 A,
id=0, exact stated electrical parameters. Generate 72 rotor phases and
source Table1/Eq18 selected mean. Expand virtual vectors into half-duty
basic dwells. The two *candidate* vectors correspond to three listed
physical dwells in all 2,880 sampled angle/radius cases, including 906
that coalesce to two adjacent equal-state intervals under the chosen
ordering. This counts voltage dwells, not transistor switching events
or source hardware PWM timing. Test two conditional forward/reversed
dwell orders at each native phase, with identical mean and sum duration.
Existing OEAL native dq electrical state derivative, with αβ hold
rotated at each RK4 derivative stage, eight substeps per physical dwell;
independent exact stationary RL+rotating EMF solution checks every
segment. 144 periods, 432 listed dwells, 3,456 substeps; native/reference
maximum difference <3.36e-12 A; physical mean identity <1.8e-15 V.
Forward/reverse final current max difference .036919 A despite same mean,
showing sequence/epoch dependence. All phase cases retained. This
conditional locked mechanical speed/single-period study does not infer
actual source switch sequencing, ADC/PWM, thermal state, transition
behavior, current ripple or complete closed-loop performance.
No original scientific/hardware acceptance.

## CLI

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_chen_idv \
  --pdf /authorized/article.pdf --output /local/result.json
OEAL_CHEN_IDV_PDF=/authorized/article.pdf PYTHONPATH=src:. \
  python -m unittest tests.test_frontier_chen_idv
```

Exact PDF required before Poppler extraction; original source table test
explicitly skipped without operator-local PDF. Native optional NumPy
test explicit when absent. No new dependency or solver backend.
