# Briz 2000 Fig14/15 original analytical ±20% inductance-estimate plots

Exact original authorized PDF SHA 4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10.
Distinct from prior Fig11 nominal and Fig12/13 experimental step response audit.
Source Table I R1.1Ω L3.7mH, nominal 200Hz bandwidth, 200Hz synchronous frequency.
In synchronous d+jq notation compare cross term jωe Lhat*i versus complex integrator
gain Ki+jωe Kp. Stationary plot frequency f corresponds to s=j2π(f−fe).
Interpret 0.8L/1.2L labels as estimated inductance with actual plant fixed, Kp=Lhatωbw,
Ki=Rωbw; compare opposite interpretation (actual plant varies and tuning fixed).
Closed-form transfer checked against independent complex matrix steady solution and
native RK4 harmonic trajectory from steady initial state, no sampled/digital PWM.

Exact PDF p822 at 180dpi source image, four Fig14/15 panels; axis boxes calibrated,
ten selected frequency columns, nearest unlabeled dark ink only (curve overlays and
text can contaminate). Do not infer individual curve identity from nearest ink.
Separate high positive-frequency label order: 1.2L magnitude/phase above 0.8L as
visually shown. The estimate branch fits order; the opposite actual-variation branch
reverses it even though its unlabeled proximity is close.
Conditional dense 1Hz sweep computes complex difference from nominal, peak frequency
and mean difference near synchronous vs stationary DC; no finite hardware waveform.
This tests source analytical FRF and interpretation only, not original experimental
step response, nonlinear inverter or motor. No author correction or hardware acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_briz_l_sensitivity \
 --source-pdf "$OEAL_BRIZ_PDF" --out briz-l-sensitivity.json
```
