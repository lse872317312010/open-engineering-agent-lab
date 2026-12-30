# Colgate/Brown 1994: original Figure 4 Z-width audit

DOI 10.1109/ROBOT.1994.351077, exact six-page archived conference paper,
https://cim.mcgill.ca/~hayward/Teach/papers/Part-II/Colgate-Brown-94.pdf,
SHA-256 `7d49a321b762d768ce32530d3a62813fcbbdb9b18e31ae7631dbcf0d050c0ee2`.
Use the authorized local PDF. PyMuPDF imports only after exact source
identity is verified; the original is not redistributed.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_colgate_figure4 \
  --source-pdf "$OEAL_COLGATE_PDF" --out colgate-fig4.json
PYTHONPATH=src:. python -m benchmarks.classic_colgate_figure4 \
  --source-pdf "$OEAL_COLGATE_PDF" --out colgate-fig4.json --verify-only
OEAL_COLGATE_PDF="$OEAL_COLGATE_PDF" PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_colgate_figure4.py
```

Classic 8.7 previously validated the ideal in-wall Eq. (2)–(4) sampled
model and synthetic variable-clock limits. This independent extension
uses 102 actual plotted vector markers in all 16 configurations of the
one-subject original Fig. 4, not a new synthetic wall simulation.
The plotted criterion is whether a trained human subject could induce
visually sustained oscillations; it is not robust mathematical passivity.

Original marker centers are calibrated to the printed rotary stiffness
(Nm/rad) and damping (Nm s/rad) ticks. The reviewed vector order and markers
are pinned to the source SHA. Half a PDF point in each axis provides a
conditional plotting error box. The zero-stiffness markers (including
extra zeros beyond the falling boundary) are retained, not treated as
successful positive-stiffness conditions. Maximum marked positive-B
extent is not an interpolated exact maximum achievable damping.

Eq. (1) is evaluated independently on 2,049 frequencies including the
analytic DC limit and Nyquist point, compared with Eq. (4)/(6a,b) for
every marker. The source's 30 Hz filter cutoff is evaluated under both
analog time-constant and exact backward-difference digital -3 dB
interpretations; the author implementation is not known. The existing
generated OEAL Eq. (4) model is checked on the 32 unfiltered positive
markers in its admitted B domain (other markers not silently clamped).
Negative B uses the DC bound and is not relaxed by filtering.

The plotted peak stiffness and positive marker damping extent increase
in all eight matched damper-engaged versus disengaged pairs. At high
sampling rate, filtering expands the engaged high-resolution B extent
from roughly 0.4 to 1.0 Nm s/rad, and low-resolution extent from 0.4 to
0.6, while the observed peak stiffness declines. The nominal attached
damper coefficient alone (approximately 0.22 Nm s/rad) is insufficient for
the ideal passivity inequality at 39 of the 48 engaged positive markers
even with the conditional plot and cutoff box; a hypothetical +10%
coefficient sensitivity leaves 38. The other nine do not establish
passivity. Total inherent damping, human impedance, original controller
filter coefficients, exact trial clocks and complete trial measurements
are unknown. The discrepancy is not author error or a claim of unstable
hardware. It shows why a human tested gross-stability envelope must not
be entered as a certified passive operating envelope.

## Complementary native experiment

The [unilateral wall and passive mechanical surrogate](classic-colgate-unilateral.md)
uses the same exact local PDF and all 16 reported source settings. Its native
conditions and retained failures are separate from the original Fig.4 marker audit.
