# Fang fixed24 original Fig. 9 and Fig. 12 visible midpoint comparison

Fang and Chen, [DOI 10.3390/en17112649](https://doi.org/10.3390/en17112649),
Energies 2024, 17, 2649. Exact local publisher PDF (7,655,586 bytes,
SHA-256 `99947b7365d43dd235a6b51851acd031b167ff2a7843716eeda329625149ebaf`),
printed pp. 12–13. Its original embedded RGB chart identities are pinned.
The PDF contains repeated hidden image objects from nearby pages; visual
page render confirmed the correspondence of visible Fig. 9 (page 12)
and Fig. 12 (page 13) to extracted image ordinals 1, 6 and 7.
This assessment does not cover Fig. 13 source charts (a separate gate).

Run offline with authorized original PDF, optional Pillow/SciPy, and Poppler:

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.fang_source_plateaus \
  --source-pdf /authorized/source.pdf --out /local/fresh-result.json
OEAL_FANG_PDF=/authorized/source.pdf PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 \
  python -m unittest discover -s tests -p test_fang_source_plateaus.py
```

No raw image, raw PDF or digitized plotted trajectory is exported. Source
metadata, original-PDF/decoded-RGB hashes and engineering aggregate values
are emitted; these are not reproduced author sample files.

## Nominal displayed timing: Fig. 9
The paper states 10 kHz PWM updates. At each panel's expected 0.5 ms step,
identify the black reference vertical edge, then red predictor and blue
measured current vertical ink in their expected disjoint neighborhoods.
Require adequate vertical support; take full edge thickness plus ±2 px
location/axis-scale allowance. Fig. 9 visible delays (ms):

| Controller | Predicted red | Blue |
|---|---:|---:|
| DPCC | .0757–.1258 | .1711–.2219 |
| MFCC | .0691–.1258 | .1711–.2285 |

One and two 100 µs periods respectively lie in both display intervals.
This corroborates the visible ordering; it does not resolve whether the
author's logged predictor/current/PWM/ADC epochs are issue, load, endpoint
or an interpolated/held display. No hardware timing measurement is inferred.

## Fig. 12 four source display branches
Use the visible black reference edge to align relative time in each panel.
Read blue color ink in a ±3 px window at the midpoint of each nominal
0.1 ms interval, post command. Three color thresholds; exclude known
legend rectangles and axes, retain full selected ink span plus 2 px
vertical allowance and ±1 px ordinate calibration. A window with
insufficient visible color or axis censoring is omitted, never filled
from native data. All 60 windows are eligible here; their interval
uncertainty is a visible raster envelope, not measured sample confidence.
No exact author sample waveform or clock is recovered.

Reuse the existing `ab7_fang.trial` native/independent oracle, at the
unchanged speed proxy fitted previously from Fig. 11(a) pre-edge (not
author speed). No fit to the new source windows, no new plant solver.
All four cases retain the prior 0.2 A command and 10 kHz model clock;
Fig. 12(d) uses the existing P1 double-inductance trial named f13b,
aligned by relative n. The Fig. 12 caption labels MFCC, not its gain
branch; P1 is the existing conditional hypothesis. We compare actual
native old-sample and next-sample values to the same source envelopes,
without selecting the better alignment after looking.

| Panel | Conditional native epoch n inside | n+1 inside | Max n outside gap A |
|---|---:|---:|---:|
| 12a DPCC, gamma L=.5 | 7/15 | 8/15 | .00655 |
| 12b MFCC/P1 candidate, gamma L=.5 | 0/15 | 3/15 | .03847 |
| 12c DPCC, gamma L=2 | 1/15 | 0/15 | .43023 |
| 12d MFCC/P1 candidate, gamma L=2 | 6/15 | 5/15 | .15795 |

The source-visible blue midpoint span for 12c includes negative values;
the existing conditional native trial does not. The source last ten
displayed midpoint spans at double inductance are −.0790–.3819 A
for DPCC and .0619–.2619 A for MFCC. This is a finite-window display
contrast, not proof of the exact original controller stability,
settling time or author operating conditions. Old and next native
comparison totals 14/60 and 16/60 only: neither reproduces the full
original figure. Positive qualitative direction does not imply
numerical agreement. Keep the independent model/plant oracle errors,
all four native conditional radii and source-wide failure evidence.
No original science/hardware acceptance.
