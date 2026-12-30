# Classic 4.2 Zmood/Holmes: original Figures 9 and 11 source audit

DOI 10.1109/TPEL.2003.810852, author PDF SHA-256
`b3bd83b4040d0365fec30c6e0639ee3ff6f18f476f517ad80fe70dc6a874221d`,
nine pages, IEEE TPEL 18(3), 814–822. Exact previously authorized local
PDF is required, and is not distributed with the code. PyMuPDF is optional.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_zmood_bode \
  --source-pdf "$OEAL_ZMOOD_PDF" --out zmood-bode.json
PYTHONPATH=src:. python -m benchmarks.classic_zmood_bode \
  --source-pdf "$OEAL_ZMOOD_PDF" --out zmood-bode.json --verify-only
OEAL_ZMOOD_PDF="$OEAL_ZMOOD_PDF" PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_zmood_bode.py
```

Extends classic 4.2's existing ideal Eq. (7) generated held-error model
and native RL/sensor-port evidence. The newly studied plots are not
switched simulation or raw physical current recordings.

- Fig. 9 labels Kp=1, Ki=10, omega0=2π50 rad/s and omega_c=9 rad/s.
  Printed Eq. (10) yields peak 20.8279 dB. The actual source graphic
  peak is 25.773–26.598 dB. Six magnitude and eight phase regions
  were selected from visible source trace away from grids and legend.
  A conservative ±4 raster-pixel x/y box covers graphical calibration
  sensitivity, not a statistical error interval. The printed equation
  overlaps 1/14 feature intervals; doubling numerator only overlaps
  14/14, halving denominator damping only overlaps 2/14. The latter
  two have identical theoretical resonance peak (26.4444 dB), so
  peak alone does not distinguish them. Complex transfer functions
  are independently checked against state-space oscillator solves on
  each 201-frequency feature grid. Branches are explicit sensitivities,
  not a fitted or approved correction.
- Fig. 11 printed horizontal units are rad/s. The marked proportional
  crossover interval is 1885.8–2028.4 rad/s (300.1–322.8 Hz), while
  the prose reports 3 kHz. The measured-feedback topology in Fig. 7,
  Table I R=2 ohm, L=5 mH, Vdc=200 V, Kp=.1 and the stated 100-kHz
  **modeled** sensor cutoff produce 3979.87 rad/s (633.42 Hz).
  The 10-mH full-bus sensitivity overlaps the plotted boundary and
  low-frequency plateau; half-bus 5-mH sensitivity overlaps the
  boundary but not the plateau (18.20–21.65 dB). Neither is a claim of
  actual source hardware parameters. The source figure/text/parameter
  ambiguity remains. Actual sensor transfer measurement is unknown.
- In Table I the proportional gain equals Eq. (13)'s analog sine-
  triangle PWM critical gain, .1; therefore the linear model plot
  is not by itself a PWM scheduling/stability certificate.

No source model parameters are silently corrected. Raw plots and
hardware, precise PWM conventions, combined gain mapping, computation
delay, saturation behavior and actual component calibration remain
unverified. No full reproduction or hardware acceptance.

Separate native [Table II three-phase switched R-L loop](classic-zmood-switched-rl.md) retains carrier and gain timing hypotheses and high-gain/one-tick failures. It is not the original Fig17 induction hardware.
