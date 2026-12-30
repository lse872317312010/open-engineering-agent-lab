# He ZOH dual-sampling: source displayed activation, not hardware timing

He et al., Sensors 26(3), 1072, DOI 10.3390/s26031072, publisher source
https://www.mdpi.com/1424-8220/26/3/1072. Fig.11–14 are original author
**experimental-output plots** at 2000 and 500 rpm, 4 Nm, with 0.5 A
10 Hz d-axis injection. Data availability is on request. No raw ADC,
PWM, regressor, coefficient history, FFRLS initialization, or author
firmware is available. The plotted zero segments do not represent
physical zero motor parameters.

The four exact HTML-linked JPEGs, 550 px wide, are pinned in PINS,
along with per-panel axis calibrations read visually from labels/ticks.
Their article is CC BY 4.0; raw images are not redistributed by this
benchmark. Download via exact URLs from image_url() or use an already
authorized copy, named fig011.jpg through fig014.jpg in a source folder.
No network in benchmark. Requires optional Pillow + normal numpy.

Each R/L/flux trace uses the red/green/blue solid-ink excess, three color
thresholds, three bands spanning 10–40% of nominal, both y-anchor
perturbations ±1 pixel, and x-anchor/ink perturbations ±1 pixel. This
crosses well below the nominal dashed line and verifies a continuous
graphical zero baseline before the rise. Missing sensitivity variants
are retained; the output is a bounded raster reading, not raw event time.

At 2000 rpm, Fig.11 proposed R/L cross near 1 s and flux near 2 s.
Fig.12 proposed under the same stated 2000 rpm/4 Nm condition has all
three near 1 s. Even with axis and color uncertainty, Fig.11 flux is
0.819–1.207 s after R and 0.819–1.250 s after L; its flux crossing is
0.810–1.243 s later than Fig.12. Different run/plot alignment or hidden
plot activation/masking could explain this. It is NOT evidence of a
particular author coefficient schedule or sampling/load delay.
One cannot bind a common author startup time from these plots alone.

The tail at 8–9.8 s excludes a ±2 pixel band around nominal reference,
requires ≥80% x coverage, and reports the whole visible range expanded
by 3 px. It is an approximate consistency check, not an exact steady
mean, and retains 3 ambiguous panels (Fig.11 both flux traces, Fig.14
proposed inductance). No original averaging window is known.
21 remaining panels' printed values lie within those wide intervals.
A match grants no dynamic replica, scientific or hardware admission.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX=/tmp/oeal-he-fresh \
PYTHONPATH=src:. python -m benchmarks.he_source_activation \
 --source-root /authorized/he-figures --out /existing-parent/he-audit
# Same command with --verify-only checks a previously published output.
OEAL_HE_FIGURE_ROOT=/authorized/he-figures PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_he_source_activation.py
```

Next useful source request: original synchronized traces with units and
ADC/PWM epochs, parameter output enable/reset and initialization events,
FFRLS priors/update order, compensation timing and logged reference
commands. Existing OEAL Eq5/FFRLS/native conditional simulations are
separate; this diagnostic adds only a publication-output target contract.
