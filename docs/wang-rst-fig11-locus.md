# Fixed24 Wang two-DOF Fig11 robust root-locus source check

[DOI 10.1631/FITEE.1601390](https://doi.org/10.1631/FITEE.1601390),
exact publisher PDF 13 pages 1,354,191 bytes, SHA256
97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d.
Licensed redistribution not asserted; no source PDF, plot images, or
reconstructed raw point set distributed. Page 577 (PDF p9), Fig11 is original
numerical robust root locus, not physical measurements. Source Sec4.3 says
R and L deviations 0–40%, ω 2π50 through 2π800 rad/s; text notes physical
R increases, L decreases; exact deviation denominator, sign, correlation
and authors' discrete grid are not specified. Table1 R=.171 Ω, L=3.521mH,
Ts100 µs; design pole p=.5464 and Eq23 cancellation factor.

Reuse existing source-bound nominal RST coefficient formulas, extend
the full unsaturated characteristic D(z^-1)=(1-a z^-1)S+b z^-2 R
to 16 nominal speed values spaced50Hz × independent 5 R deviations ×
5 L deviations. Two explicit branches: actual plant R(1+dR),L(1-dL)
with nominal controller; or nominal physical plant and controller estimates
Rhat=R(1-dR), Lhat=L(1+dL), consistent sign direction with Section5.2
biased design but not assumed Fig11 sweep. These two conventions are
not mathematically equivalent for relative percentages. No global
robust stability or voltage-limited experiment claim.

Independent 5×5 augmented old-state current/command recurrence
characteristic matches the fourth-order polynomial plus redundant zero
eigenvalue (max coefficient discrepancy <1.3e−14); polynomial and matrix
spectral radius discrepancy <2.9e−14. Nominal reproduces Eq18 and prior
50/200Hz binding coefficients. Reduced reference p³ transfer never used
as disturbance or internal stability criterion. Actual 1600 finite cases:

| Branch | 2DOF-1 unstable/boundary | 2DOF-2 unstable/boundary |
|---|---:|---:|
| actual R up/L down | 0/400 | 15/400 |
| estimates R down/L up | 0/400 | 0/400 |

Max 2DOF-2 actual-plant pole modulus1.0483246 at 800Hz,dR0,dL.4;
100-tick homogeneous scalar recurrence initialized on that eigenmode
grows by about 112× (exact numeric report), independently matches
lambda^100; no current amplitude, nonlinear instability, hardware fault
or source author error claim. Estimated branch max modulus .9979422.
Do not equate this discrete lattice with a continuum or infer which
uncertainty branch the authors used.

Private exact page RGB crop of Fig11 zoom maps, three color thresholds 35,
45,60 and ±5 raster-pixel localization. Non-blue color condition excludes
blue arrow/outline and grayscale plot; colored marker extrema only.
Retain **bounding rectangles**, not point correspondences or a statistical
confidence interval. Zoom clipping is separate from disagreement; source
plot cannot show every pole beyond real axis range. Display rectangle
contains 325/326 and 325/350 in-zoom outer candidates for 2DOF-1
(actual and estimate branches respectively); 2DOF-2 contains 365/385
and 384/400. Actual 2DOF-2 has 15 outer poles outside zoom and all 15
unstable/boundary cases (count, not point matching). Source states stable
at tested points; our explicit alternate convention need not satisfy it.
This is a new ambiguity/failure, not evidence of source fraud or author
error. No raw sweep coefficients or source program obtained.
Distinct from Fig14/15 current-waveform experiment and existing RST
nominal core confirmation.

```sh
PYTHONPATH=src:. python -m benchmarks.wang_rst_fig11_locus --source-pdf /authorized/paper.pdf --out /fresh/result.json
OEAL_WANG_RST_PDF=/authorized/paper.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_wang_rst_fig11_locus.py
```

Optional PyMuPDF for source image only; NumPy finite lattice and negative
recurrence tests have no SciPy dependency. No network, no hardware or
scientific acceptance.
