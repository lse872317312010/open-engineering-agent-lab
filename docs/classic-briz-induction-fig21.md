# Briz/Degner/Lorenz classic5.1 Fig21 induction-current display audit

Exact source DOI 10.1109/28.845057, IEEE TIA36(3):817–825 (2000).
9 pages, 255,219 bytes, SHA256
`4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10`.
Same previously verified public author/institutional source as Fig9,
Fig12/13 and Fig14/15 evidence. This supplement is distinct:
Fig21 six actual induction motor q-axis current step displays **without**
explicit back-EMF decoupling; do not treat as RL Fig12/13 or decoupled
Fig17. Paper source and display pixels remain operator-local.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_briz_induction_fig21 \
 --pdf /absolute/source.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_BRIZ_FIG21_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_briz_induction_fig21.py
```

PDF/native RK4 source checked by SHA prior to computation; exclusive
same-parent staged output, no overwrite.

## Actual source display

Page8 printed p824 Fig21, six panels, 360dpi. Upper row classical PI,
lower row complex-vector PI; three controller zero multipliers 0.5,1,2.
Source fe160Hz, designed bandwidth200Hz. Table II r′s=.82Ω,
Lσs=5.5mH, Lm=148mH, Lr=150mH, Rr=.36Ω; 6kW, four poles.
Step approximately −25A in graphic; use exactly −25A as explicitly
conditional model input. Each panel has separate zero and −30A tick
calibration and independently read step onset x. Eight fixed post-step
times 5,10,15,20,30,40,50,60ms. ±2 horizontal pixels and vertical
±2 pixels; axes fixed, not a statistical interval.

Measured and command traces are both black, command horizontal line
cannot always be separated. All visible interior ink union is retained,
not promoted to actual measured-sample interval. Eight of 48 columns
have ink close to lower axis (within 8–10px; axis excluded); lower bound
null/censored, not guessed. Comparison checks only whether conditional
model current center is inside the broad visible union; this is weak
and cannot establish experimental agreement even when all 8 pass.
No raw waveform or exact timing/physical instrument alignment inferred.

## Conditional native Eq10–11 coupled induction model

Fixed electromagnetic rotor frequency at 0,3,6Hz slip hypotheses relative
to synchronous 160Hz; author rated slip numerical value and experimental
speed trajectory are unavailable. Perturbation zero initial state about
an unspecified operating point. No initial physical rotor flux inference
or original encoder/observer/PWM/noise/saturation. Source Eq10 prints
r′s+jωe in an impedance sum: units inconsistent if literal. Conditional
dimensionally consistent r′s+jωe Lσs branch, Eq11 rotor flux relation.
Do not infer author correction or execute the unit-inconsistent expression
as physical impedance. Source qd converted to d+jq per earlier audited
convention. Use Kp=2π200Lσs; Ki/Kp = multiplier*r′s/Lσs;
complex integrator gain Ki+jωeKp, no explicit EMF cancellation.
Model state current, rotor-flux perturbation, PI integral, existing
OEAL RK4; independent constant affine matrix eigen/reference solution.
No fit of source timing or slip to selected traces.

18 branches, 700 intervals at100µs and1400 at50µs each, total 37,800 native
steps. Source-visible union center matches (0/3/6Hz slip order):
classical 0.5:1/1/2, 1:5/1/4, 2:8/6/5;
complex 0.5:3/4/5, 1:2/4/5, 2:3/3/5 (out of8 each).
No candidate common exact experimental match; retain mismatches and
even a broad-union 8/8 is not evidence of actual source fit. Source
configuration/observer/rotor slip, command samples and phase data remain
missing. Numerical accuracy is only same conditional model validation,
not full source scientific or hardware acceptance.
