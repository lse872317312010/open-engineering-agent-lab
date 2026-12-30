# Lisiński/Tarczewski Fig6 load disturbance: conditional cascade replay

Existing DOI 10.2478/pead-2026-0032, exact publisher VOR local 17 pages,
14,562,312 bytes SHA `fa09f6e63b82cd59c5b09880145f0c473f99b3f9e667d9557cd9636279e3d4af`.
Strict generic PDF input refuses ten control glyphs on pp1,3,4,7; no cleanup
or pass of generic source intake. Exact raw UTF8 SHA
`f3a7994e14f52d9cf1f72b663cb0c3f0c28cb7b05c303b54477ad1a95d4ccf08`.
Source Fig6 p13 embedded xref118 1888×1282 CMYK converted by PyMuPDF to RGB
exact decoded pixel SHA `2ec6a3e14760dc031e3587e19bb8429e327b7114ba5076ad650b12e5884c4635`.
Operator supplies verified exact local `article.pdf` and `fig6.rgb`; to create
RGB locally from the authorized original:

```python
import fitz
from pathlib import Path
with fitz.open('article.pdf') as pdf:
    img = fitz.Pixmap(fitz.csRGB, fitz.Pixmap(pdf, 118))
    Path('fig6.rgb').write_bytes(img.samples)
```

Do not distribute source bytes, image or raw source data. Image read requires
only NumPy after exact local pixel identity; no PyMuPDF for replay itself.
All four panels use axis 0–1s/±10mrad, three overlapped inertia colors.
Aggregate onset minimum from [.30,.46) and release maximum [.60,.72),
color thresholds 25/35/45 plus five-pixel calibration/stroke aperture;
this is a bounded graphical envelope of all three curves (not per-inertia
source data, confidence interval or exact raw waveform). Source all traces
overlap. Source Fig6 caption 2Nm applied in (.3,.6)s, while plot onset minimum
near .37–.38s, an observed timing gap, not evidence of an undocumented ramp.
Do not force simulation load rise, delay or observer fit to those peaks.

Source Table4: 10kHz/100µs, R1.05Ω, L12.7mH, flux.2544Wb, p3, B.014,
J .0072/.0177/.0313 kgm², voltage gain Kpp100, current reference limit ±5 A,
speed reference ±50 rad/s. Fig1 and Table1 full CCS position PI150/8.3333,
hybrid200/8.3333, both speed1.18/8.3333, current PI.2386/82.6772. Exact
source PI units, load Luenberger observer gain, actual reference, initial
conditions, encoder/noise, load rise, physical voltage epoch and hardware
mechanics not provided. Use conditional stationary zero position (consistent
with Fig6 θ around zero), zero initial state, hard opposing load on [0.3,0.6)s
with exact grid boundaries (one sample distinction from open caption),
old-integrator-output and inward-release antiwindup, nominal source cross
coupling cancellation. Scope full and hybrid CCS only; do not invent FGM
Nesterov parameters or observer dynamics. For oracle branch exact load/Kt
is immediately fed forward: intentionally unattainable perfect observer,
not author algorithm; off branch no load estimator. Native physical torque
constant 1.1448 from p/flux vs source rounded Kt1.14 in oracle. Explicit
current PI normalization scale100 vs literal physical scale1 retained;
100V circular ideal dq voltage bound, not inferred DC bus. Hybrid PVVS uses
prior existing source polynomial, four candidates with signed e, measured
speed in second prediction, k+1 vs k+2 old held forecast; one-period held
command. Full CCS same-period or one-period hold are explicit alternatives.
No author SVM switching, measured ADC/encoder waveform, ripple or hardware.

21 complete 1s cases/210,000 ticks; native free mechanical and dq PMSM
RK4, same-epoch independent direct differential RK4 at 25µs every 50th tick;
local maximum current error 6.6e−11A, speed4.5e−11rad/s, angle1.6e−13rad.
The independent inverse-voltage candidate current cost identity differs
≤2.67e−15 A². Local same-input reference is not independent closed-loop
trajectory equality. Retain sparse 10ms aggregate samples of native output,
not reconstructed source traces. Display and native peaks use fixed windows;
window-edge extrema are not claims about global peaks. Compare extrema across
all three inertias only, never identify hidden individual source curves.

Full CCS source aggregate −8.503…−8.119/+9.040…9.424 mrad; conditional
normalized off branch −12.693/+11.813, oracle −.216/+.221. Hybrid source
−6.200…−5.816/+8.196…8.580; native k+1 off −11.979/+12.068, oracle
−1.692/+2.450. No aggregate amplitude comparison matches any source interval;
three release time intervals happen to overlap, all onset times fail. Literal
physical PI gain branch peaks −872mrad in fixed window, exceeds actual 5A
current reference bound and for Jmin exceeds actual50rad/s speed reference
bound, demonstrating that reference limits do not assure state limits. These
are conditional model discrepancies, not source author errors or evidence of
actual observer implementation. No scientific/hardware acceptance.

```sh
PYTHONPATH=src:. python -m benchmarks.lisinski_fig6_load \
 --source-root /operator/local --output /operator/new/result.json
```
