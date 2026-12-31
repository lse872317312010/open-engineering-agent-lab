# Wensing Fig. 4 source-scoped modal frequency comparison

DOI 10.1109/TRO.2016.2640183, existing private 14-page author proof,
SHA-256 `839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4`.
The exact original PDF is operator-local and not redistributed.
This extends, and does not change, the prior Wensing static component,
unilateral impact, forced SEA and historical original-value gates.

```sh
PYTHONPATH=src:. python -m benchmarks.wensing_fig4_modes \
  --pdf "$OEAL_WENSING_PDF" --output modes.json
PYTHONPATH=src:. python -m benchmarks.wensing_fig4_modes \
  --pdf "$OEAL_WENSING_PDF" --output modes.json --verify-only
PYTHONPATH=src:. python -m unittest discover -s tests -p test_wensing_fig4_modes.py
```

Fig. 4 caption: body 32 kg, leg 3 kg, inertia 0.010 kg m², radius
0.1 m, interface spring 1e6 N/m, and series stiffness 10 to 1e5 Nm/rad.
The nine log-spaced decades/half-decades, including endpoints, were
chosen before numerical comparison. Page 4 contains five geometric
vector paths, each 19 straight segments; signed colors, dashes and
legend stroke correspondence were authenticated. The red dashed legend is
printed tilde omega1 and blue dashed legend tilde omega2 (embedded font
extracts omega as "!"), while curve order and equation annotations bind
red to upper Eq22 and blue to lower Eq21. The comparator follows the
latter geometric/equation association, retaining the conflicting
legend labels without adjudicating author error. We calibrate both log axes
from printed decade tick strokes, not from model fit. Tick residual
is 0.00003052 point. At each fixed stiffness, curve centers come from
straight interpolation in display coordinates; the two conditional
display envelopes include ±0.5 or ±1 point horizontally and vertically,
plus source half stroke width vertically, with horizontal clipping
only at the plot boundary. These are display sensitivity checks, not
statistical uncertainty or actual source samples. Dashed path geometry
is followed through dash gaps; potential annotation occlusion is not
an independent observation of hidden ink. No raw source path coordinates,
raster, or original author PDF are exported.

Nine existing compiled static model evaluations return positive modal
frequencies and the rigid limit; physical-coordinate generalized
eigenvalues and an independent rigid inertia matrix agree within
1.14e-13 Hz. Explicit rad/s to Hz conversion is required. Eq. 21 and
22 estimates are evaluated separately as asymptotes, not additional
eigenmodes. All 45 fixed figure comparisons lie within both declared
display envelopes; wrong unconverted rad/s gives 0/45 within either.
Maximum center-relative differences for lower/upper mode are
1.17834%/0.66699%, rigid 0.21964%, lower/upper asymptote
0.89669%/0.67544%. The dashed low-stiffness approximation is not valid
as a mode at arbitrary stiffness (at 1e5 Nm/rad its prediction is
511.096 Hz versus exact lower mode 79.639 Hz). The upper asymptote
at 10 Nm/rad is 5.879 Hz versus exact upper mode 91.934 Hz.

Rigid line center 79.705558 Hz versus native 79.880625 Hz; the text
prints 79.7 Hz, so strict historical 0.1 Hz gate still **not passed**
(absolute 0.180625 Hz), despite being inside the geometric display
interval. Caption parameters only roughly approximate the physical
robot. No author error is adjudicated; no clock is defined for a
static plot, and neither measured source data, closed-loop dynamics
nor independent hardware are verified.

The runner verifies exact sources and dependencies and uses a
non-overwriting atomic output, with existing regular-file
verify-only replay. Trusted interpreter and no concurrent mutation
are assumed. PyMuPDF is optional; tests lacking it check static
arithmetic only and skip source-specific checks.
