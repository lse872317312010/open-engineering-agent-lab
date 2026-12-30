# LuGre classic 6.1 Fig.3 friction-lag source display

Exact authorized original [DOI 10.1109/9.376053](https://doi.org/10.1109/9.376053),
PDF SHA256 f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a,
2,783,197 bytes, printed p422/PDF page6. Fig3 is **author simulation** of
Hess–Soom frictional-lag observations, not raw measured hardware. Source Table I
and Eq1/3/4 friction law; 1/10/25 rad/s frequency labels. Source says sinusoidal
velocity around equilibrium but supplies no exact amplitude, offset, initial
state or solver clock. Visible support roughly 0.397–2.591 mm/s from tilted axes,
so engineering fixture v=1.5−1.1 cos(ωt) mm/s, not recovered author settings.
One pre-period continuous integration approaches periodic bristle state; initial
state is declared fixture, not fitted to any case or claim of exact author phase.

Private 150dpi p422 grayscale raster geometry 1240×1754. Affine axes from visible
origin (0 m/s,.9 N), 3mm/s tick and 1.4N tick. Seven narrow sections away
from annotation arrows, ink threshold<100, ±2 pixel horizontal selection and
±3 pixel calibration margin. Retain outer lower/upper and their span,
not individual ω curves whose ink overlaps. No reconstructed source samples,
images or measured confidence interval. Calculated extrema are from center
and two velocity aperture edges, not rigorous full-interval extrema.

Existing compiled OEAL LuGre component and exact held-input feature adapter
100µs. Initial state from independent continuous scalar RK4 with quarter-step,
continuous half-step convergence check in bristle-force N coordinates. Native
hold and old-state force independently checked against exact scalar exponential;
an intentionally new-state force differs. Reference and compiled curves use
same sampled velocity epochs, no author clock claim. Sinusoid period is not
necessarily an integer host tick; comparison excludes trailing fractional tick,
separates rising/falling interpolated values at common velocities.

Actual 71,627 compiled ticks across three frequencies. Max held force error
6.67e-16 N, update 2.23e-16 N, independent continuous half/quarter convergence
2.38e-13 N, max held vs continuous difference .000333 N. Seven source apertures:
continuous outer lower, upper and width intervals each overlap 7/7, conditional
on the inferred excitation support. Exact memoryless steady-state width zero
overlaps only 1/7 (narrow near resolution limit). In all seven velocity center
comparisons, increasing vs decreasing continuous force positive and hysteresis
width ordered ω1<ω10<ω25. Do not identify individual source traces numerically,
infer exact input, or substitute source raster for original hardware data.
Separate Fig4 breakaway, Fig6 stick-slip, Eq15 observer and held model confirmation.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_lugre_fig3_lag --source-pdf /authorized/paper.pdf --out /fresh/result.json
OEAL_LUGRE_PDF=/authorized/paper.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_lugre_fig3_lag.py
```

No network. Pillow + Poppler required only for original PDF aperture tests.
Existing compiled/native and independent calculation test runs without them,
with no SciPy. No hardware or scientific acceptance.
