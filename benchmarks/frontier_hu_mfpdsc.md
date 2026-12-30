# Hu direct-speed ultra-local model: scoped display and hidden current audit

Hailin Hu, Wei Guo, Fu Feng, Yuquan Chen, Yuhui Chen,
*A Model-Free Predictive Direct Speed Control Method for Surface-Mounted
Permanent Magnet Synchronous Motors Based on an Ultra-Local Model*,
Actuators 15(10), 549, 20 October 2026,
https://doi.org/10.3390/act15100549. Exact publisher 20-page PDF,
51,605,533 bytes, CC BY 4.0, from:
https://mdpi-res.com/d_attachment/actuators/actuators-15-00549/article_deploy/actuators-15-00549.pdf.
SHA-256 ba64d631314f5db451c013fa9d56868d8cf1fa4433f64aef940f31ef83c45b76.

No source PDF, source plot, raw data or author code is bundled. Optional
PyMuPDF and NumPy decode/render the operator-local PDF. The two exact
**PDF clipped page render** RGB identities are fixed at rendering scale 3
and original image aperture, not claims of uncompressed embedded source
image hashes. Fig.4 page16 xref377: 1179×589, SHA
4fe52c52878059dba31e09f5cb4444ab542133627299349b1f2856d3dc9e3c55.
Fig.7 page17 xref395: 1179×532, SHA
30a7547e68d9c2e7f0ddec901f00a60c3e17eab44c6a5b873f792939b3046a7f.
The exact source byte and page-render guard is checked before extraction.
No raw experimental time series are available for independent use.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_hu_mfpdsc --pdf /authorized/article.pdf --output /local/result.json
```

Set OEAL_HU_MFPDSC_PDF for optional local full source test.

## Source evidence

Table1 includes p=4, R=.165 Ω, Ld=Lq=.45 mH, rated current7.5 A,
voltage36 V, power200 W, speed3000 rpm, inertia1.89e-5 kg m².
Source experimental current sampling and PWM20 kHz, dead time5 µs.
Actual PM flux, DC-link headroom, implementation αz/αq, speed sampling and
voltage command vs applied epoch unavailable; no inference from ratings.

Fig.4: 1000 rpm, 80%-rated load step. Source label troughs PI728.5 rpm,
MFPCC681.2 rpm, MFPDSC797.1 rpm, all overlap independent visible red stroke
minima from the exact source render (3px calibration/stroke aperture).
This confirms display context, not raw peak sample or original closed-loop
reproduction. Source reports recovery1.223/.737/.304s and 600→1200 rpm
settling .365/.303/.226s, 1200→600 .541/.351/.232s in PI/MFPCC/MFPDSC order.
The benchmark does not independently measure these timing statistics.

Fig.7: 24 bars of change in speed/id/iq/ia fluctuation amplitude under
estimated—not actual physical—inductance multiplied by0.5 or2, no load.
All 24 printed percentages overlap independent bar-length display intervals
with 3px aperture. The chart's unsigned magnitude does not prove change
direction, and raw windows are unavailable. For half-inductance MFPDSC,
chart q-axis change7.8% vs prose decrease4.7%; retain both, do not choose
one or claim source error.

## Independent endpoint, delay, hidden-state and native checks

Normalize y=mechanical speed, x=alpha_omega Ts iq, u=alpha_omega alpha_q Ts² uq,
f=Ts Fz. Eq28–31 insert end-of-step current into speed Euler. Under **constant
current derivative** and zero other forcing, endpoint y+x+u differs from
continuous held acceleration y+x+u/2. This is not a new author model,
nor proof that the right-endpoint discrete approximation was not intentional.
Eq32's same command twice y+2f+2u differs from a real one-tick queue
y+2f+u_prev+u whenever commands differ. 27 OEAL compiler probes match
independent midpoint/port algebra at <9e−16.

Eq45/48 gives the ideal scalar no-delay characteristic z=1-Kz/2,
0<Kz<4. In a scalar plant with oracle disturbance compensation and one
**actual** command delay, characteristic is z²-z+Kz/2, 0<Kz<2;
at Kz=2.5 radius1.1180 versus printed scalar .25. This is only an
additional queue counterexample, not the author's unobserved scheduling.
Keeping physical current state and literal Eq35 prior finite-difference
estimate, the ideal lossless held-current-derivative state
[y,x,past_u] at Kz=1 has u=-.5y-x+1.5past_u and matrix radius1.47427.
The scalar pole thus cannot by itself establish internal current stability
for this conditional model including estimated disturbance.

Native conditional electrical-mechanical primitive:
* Actual source R/L/J/p/Ts, assumed flux .015/.03/.06 Wb; id exactly
  clamped to zero by ideal d-axis voltage, no load/viscous friction,
  held q voltage and native PMSM derivative. This artificial d clamp is
  not the original d-axis RESO/controller or closed-loop plant.
* Independent exact linear matrix exponential for normalized
  [speed, scaled iq] under a held q voltage; no SciPy dependency.
  Native RK4 8 substeps per hold, basis matrices agree within 2.98e−9.
* Literal source Eq34/35 finite-difference estimator and normalized unity
  gain, both zero-delay and one-tick applied-command delay counterfactuals.
  Augmented state [speed, scaled iq, previous speed, previous command].
  For
  ψ=.015/.03/.06, no-delay radius1.46305/1.46225/1.45910, genuine
  delay radius1.67277/1.67164/1.66716. Source command may not be its applied
  voltage in delayed branch; no claim about source PWM.
* Six bounded prefixes start at synthetic 1e-4 rad/s, zero q, zero
  previous command; hypothetical 20 V command guard (not source
  hardware limit) rejects after 25/18,28/22,28/22 holds. Total143 accepted
  holds/1144 substeps. The independent exact reference uses the same
  actually issued held voltage sequence: max error1.081e−8 in normalized
  coordinate. Retain every rejected prefix; no saturating controller
  convergence claim.
* Published experimentally stable source plots remain separate. Missing
  implemented gains/limits/flux/voltage epoch/speed filtering and raw logs
  prevent inferring that the paper's actual controller is unstable or
  that these artificial conditions reproduce its hardware. No full
  scientific or independent hardware acceptance.
