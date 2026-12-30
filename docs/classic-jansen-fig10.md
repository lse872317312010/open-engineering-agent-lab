# Jansen/Lorenz 1995: original Fig. 10 modulation scale diagnostic

DOI 10.1109/28.370269, IEEE TIA 31(2) 240–247, exact institutional
archived paper https://minds.wisc.edu/items/a04a198c-7e4f-4abf-96e1-e29c2aff52f1
SHA-256 `a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34`.
The exact authorized source PDF is supplied locally and not redistributed.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_jansen_fig10 \
  --source-pdf "$OEAL_JANSEN_PDF" --out jansen-fig10.json
PYTHONPATH=src:. python -m benchmarks.classic_jansen_fig10 \
  --source-pdf "$OEAL_JANSEN_PDF" --out jansen-fig10.json --verify-only
OEAL_JANSEN_PDF="$OEAL_JANSEN_PDF" PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_jansen_fig10.py
```

Prior classic 5.5 evidence checks Eq. (9)–(17), the existing generated
lossless current/heterodyne projection, and a synthetic linear PMSM
proxy. This source diagnostic is different: actual original Fig. 10
locked-rotor frequency-sweep graphic, rotor modification #2,
approximately 0.100 A rms d-axis signal. It does not substitute Fig. 9
(approximately 0.7 A rms) or infer frequency-dependent rotor maps.

The 3 pixel/PDF-point page raster is calibrated to the printed log
frequency ticks, left ratio axis (0–0.14), right inductance axis
(0–3.5 mH). Nine visually reviewed marker groups are checked for actual
dark marker ink. A ±8-pixel marker/axis display box is assigned; the
frequency marker box is ±5 pixels. Six near-overlapping impedance
ratio square and inductance ratio triangle glyph groups are retained
as a shared interval, not separated by assumptions. These boxes are
display uncertainty, not statistical confidence limits or source
measurement accuracy.

All nine plotted ratio intervals overlap a half-modulation-over-mean
interpretation of the right-axis plotted absolute modulation, but
none overlap the literal full-modulation-over-mean ratio. At the
500-Hz and 1-kHz markers, the existing OEAL generated Eq. 13 lossless
component with normalized arbitrary 1-V excitation (not hardware
voltage) and effective inductances constructed from the plot center
values gives ideal negative/positive current ratios 0.114334 and
0.125 with half-modulation, versus 0.228669 and 0.25 with literal full
modulation. Only the half interpretation overlaps the same source
ratio windows; an independent reciprocal-axis calculation confirms
both generated branches. Outside the model adapter's admitted
500–2000 Hz domain no generated-clock run is claimed.

The figure's absolute modulation may be a peak-to-peak or differently
scaled quantity while the Eq. 13 parameter is half the axis
inductance difference. This is an interpretation ambiguity, not an
assertion of error in the author experiment. The plotted impedance
ratio is separately distinguishable from the inductance ratio at
approximately 100 Hz and 20/40 kHz. It should not be presumed equal
to the lossless model's current ratio at all frequencies. Real rotor
skin-effect maps, inductance convention, phase, excitation source and
original observer/filter/PWM remain unverified. No raw measured
inductance table, full original reproduction or hardware claim.
