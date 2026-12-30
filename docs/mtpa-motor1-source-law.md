# Fixed24 Motor1 saturation MTPA: source law versus reported high-current gain

Source Electronics 2024 13 699, DOI10.3390/electronics13040699,
exact 17-page publisher PDF 2,373,937 bytes
SHA256 bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b.
Section4.1 printed coefficient fits, Eq17–21, Table1, Section4.2 Fig10
prose, conclusion. Separate from prior Motor1 Fig8/9 standstill parameter
identification and Motor2 Fig14/15 trajectory/torque audit. Source text
and formulas only, no rendering or reconstruction of source Fig10.
No source raw acquisition or author controller.

Source Motor1 fitted q-current functions:
Lq(q)=−4.621e−5 q²−8.841e−4 q+.04907 H;
psi_m(q)=−.00829 q+.4394 Wb. Fitted Ld=.02624H/R=.84Ω;
nominal Ld=.0241H/R=.78Ω. Source observed flux at iq=2A .4214Wb,
fit .42282Wb, Lq fit at 2A .04711696H (not separately verified measured
inductance). Table1 rated current12A, DC link200V, rated800rpm,
pole pairs3; Table1 does not state whether rated current is peak or RMS.
Eq19 defines Is as phase current amplitude, not the Table1 nameplate
convention. Use Is≤12A as a conditional peak-amplitude cap without
any inferred RMS conversion. Fig10 actual
operating speed, DC-link, sensor scaling, exact scheme1 fixed values
and fit-domain support not recovered. Conditional source fit evaluated
only positive q within conditional amplitude cap 12A, refuse negative q
or outside this cap;
this bound does NOT establish original identification support over
whole disk or cross-saturation validity. No inherent flux consistency
or full differential inductance model established.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.mtpa_motor1_source_law \
 --pdf /absolute/source.pdf --output /absolute/fresh.json
PYTHONPATH=src:. OEAL_MTPA_MOTOR1_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_mtpa_motor1_source_law.py
```

Source three schemes: fixed parameters, Lq varying alone, both Lq
and PM varying. Exact fixed constants unspecified, so conditional
branches fixed c/e intercepts, fixed iq2 observed PM + fit Lq,
nominal fixed Lq/PM; Lq-only with either intercept or observed iq2 PM.
All compared to full both-vary model. For each .5:0.5:12A circle and
two reference Ld choices, solve Eq20 stationary angle with bisection
and Eq21 stable algebraic negative root. Independent direct torque
finite grid spans whole positive-q semicircle (8193 samples; sampled
lower bound only), independent angular derivative finite difference.
288 distinct reference computations, applied to both common
plant-Ld branches (576 reference/plant cases). All schemes compared
on SAME full nonlinear fit + given plant-Ld; original separate
reference model torque also retained. Native amplitude-invariant
PMSM torque identity compared to direct expression, error0 on reviewed
runtime. Root error≤7.11e−15A and angular derivative≤8.89e−10Nm/rad.
This verifies a conditional static source law, not an author optimizer.

Source Fig10 prose nearly same ≤6A; visible differences >7A,
conclusion maximum output torque +2.1% vs fixed for current >9A.
For matched fitted-Ld reference/plant, calculated gain vs fixed
intercept .01065… .02641% across >9A; vs observed iq2 variant
.00259… .00914%; vs nominal fixed .00188… .00737%.
All six scheme variants and common plant-Ld/reference-Ld crosses kept.
Highest gain vs any fixed variant across all tested >9A conditions
+0.0766806%, not reported +2.1% (printed one-decimal precision).
Some cross-Ld full-law reference cases produce negative improvement
(e.g. −.13383% vs nominal fixed if nominal reference Ld but fitted
plant). No author error proven: source exact fixed constants, actual
current magnitude, cross-saturation and torque/angle/speed records
missing. Comparing schemes on own optimization model would not give
same-plant gain, so do not conflate it with performance.

Conditional 0/600/800rpm, 200V bus, ideal SVM phase voltage peak
115.47005V. 1728 native steady torque/voltage cases; 0/576 infeasible at
0 or600rpm, 183/576 infeasible at800rpm. Steady derivative residual
≤5.9e−13A/s computed at requested voltage is **not** voltage feasibility.
Worst requested127.52799V, reference identified-Ld Lq-only e, 12A,
nominal-Ld common plant. Apply ideal radial clip then 100µs frozen
parameter fixed-speed dq hold; two native RK4 50µs steps compared with
independent exact affine matrix exponential 35-term series (not
paper switching or controller). Current change +.037645/−.024616A,
difference7.38e−12A; zero-speed same-point control unchanged.
This deliberately does not claim current-dependent fit is exact
differential inductance; dynamic local physics is frozen parametrization.
No physical loss, drive or hardware assertion.

Exact source/native pins, staged fresh exclusive output; actual and
minimal3/3 each, BLAS1/9 byte-identical reviewed runtime aggregate
SHA256 ed75b6b5aa7e1a0575e1cb39fbed2ff6482e732f879f41837a169491aea6dfff.
No source plot/raw data; no full science or hardware acceptance.
