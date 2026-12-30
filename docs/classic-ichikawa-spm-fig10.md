# Ichikawa et al. 2006 SPM original Figures 6, 7 and 10

DOI 10.1109/TIE.2006.870875, IEEE TIE 53(2), 363–372,
exact institutional copy https://nagoya.repo.nii.ac.jp/record/7900/files/doki.pdf,
SHA-256 `3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998`.
The exact authorized PDF is supplied locally, not distributed. PyMuPDF
is loaded only after source hash verification.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_ichikawa_spm_fig10 \\
  --source-pdf "$OEAL_ICHIKAWA_PDF" --out ichikawa-spm.json
OEAL_ICHIKAWA_PDF="$OEAL_ICHIKAWA_PDF" PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_ichikawa_spm_fig10.py
```

Classic 3.3 already checks Eq. (20)–(25), Euler/ZOH differences, source
Fig. 4 and conditional IPM Fig. 11 LPF response, and synthetic native
identification. This separate source diagnostic covers the **SPM**
500 rpm Fig. 6 no load, Fig. 7 rated load and Fig. 10 load change.
The selected plateau windows exclude labels and expected ramp regions.
No original ADC, voltage, current, rotor angle or RLS time series
are recovered from these graphics.

The source paper is rasterized at three pixels per PDF point. Printed
axes are independently calibrated; visually selected trace strips
provide column-centerline medians and stroke intervals. Empty or
obviously grid-contaminated columns are not imputed. The ±2 and ±4
pixel trace/axis tick boxes are conditional graphical sensitivity,
not confidence intervals or actual hardware tolerances.

Fig. 6/7 nominal inductance medians are 3.229/3.232 mH, consistent
with approximately equal selected source plateaus. Fig. 10 pre,
rated-window and post medians are 3.613/3.338/3.634 mH, respectively.
The Fig. 10 post vs Fig. 6 no-load median difference is +0.405 mH;
the narrower ±2 pixel boxes barely separate but ±4 pixel boxes
overlap. All R pair boxes overlap even at ±2 pixels. This is
sensitivity to graph precision and different runs, not a contradiction
of the source's qualitative approximate equality. Do not treat it as
a measured magnetic or physical resistance parameter change.

Five selected display-center parameter pairs are passed through the
existing generated OEAL Euler invariant converter using coherent
isotropic matrix coefficients. A separate scalar RL exact ZOH inverse
at zero cross-coupling tests the numerical convention: if the
Euler-fit coefficients were an exact held-voltage scalar pair, the
continuous equivalent L would differ by about 0.057–0.061 mH, much
smaller than the nominal +0.405 mH display difference. This is a
conditional numerical scale comparison only; the source rotor
operates at 500 rpm and the actual transformed voltage/current
epoch and rotating observer are not reproduced. The original
fitted parameter values are not silently converted.

Angle-error source strips are audited at dark thresholds 80, 120 and
160. For Fig. 10 all accepted median centerline columns stay within
the source ±3 electrical-degree claim under nominal calibration
(maximum about 2.745 degrees); the stroke envelope and expanded
calibration interval extend beyond that. Fig. 6 and 7 show
threshold-sensitive nominal centerline excursions. These are
display columns of compressed traces, not original samples or
certification of peak angle error. No sensorless closed loop,
original trial reproduction or independent hardware acceptance.
