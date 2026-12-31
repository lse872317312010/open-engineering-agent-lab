# Sun original Fig. 7/8 displayed FFT audit

DOI 10.1109/TIE.2025.3552258, operator-local exact issue PDF, page 9871.
Source SHA-256 9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17,
6,566,355 bytes. Do not redistribute the licensed PDF or plot geometry.
This extends the existing source-geometry evidence, not a controller model,
raw FFT, or hardware acceptance.

```sh
PYTHONPATH=src:. python -m benchmarks.sun_fig78_fft_display \
  --pdf "$OEAL_SUN_PDF" --output fft.json
PYTHONPATH=src:. python -m benchmarks.sun_fig78_fft_display \
  --pdf "$OEAL_SUN_PDF" --output fft.json --verify-only
PYTHONPATH=src:. python -m unittest discover -s tests -p test_sun_fig78_fft_display.py
```

Four methods × two figures. Authenticate each phase plot's actual boundary
strokes and seven 0–0.6s time ticks, distinct ±10A and zero y tick
calibration; do not define the time axis from the first/last blue vertices.
The phase path extent must agree within 0.005 point. Each harmonic plot
has eight integer order ticks 0–7 and y ticks 0/.2/.4/.6 labelled Mag;
no absolute amplitude convention is inferred. 75 filled bars with matching
black outlines, including open top-clipped outlines (MPCC/MFPCC-ESO/VSINC
bin 10, MFPCC bins 9 and 10), are authenticated. Fitted spacing
0.0999919–0.0999971 orders, max fixed 0.1-order grid residual 0.009232 pt.
Paired Fig7/Fig8 bar heights differ at most 0.000123 pt, repeated Fig8
layer heights exactly equal. These are display bars, not a set of
raw FFT coefficients. Do not reconstruct original THD from clipped values.

The 5th and 7th annotations vs calibrated displayed bar magnitudes:
MPCC .5896/.3803 vs .590253/.380367, MFPCC .5087/.2985 vs
.503440/.298506, ESO .5838/.2189 vs .583842/.218938, VSINC
.3289/.1739 vs .328965/.173810 (Fig7; Fig8 near identical).
Nominal fixed y-axis sensitivity ±0.05, ±0.25, ±0.5 point on bar
top height (not statistics, no unknown normalization correction).
MFPCC 5th printed .5087 lies outside the first two ranges, within the
widest; all others within all three. No author error inference.

Printed header fundamental 106.67 Hz and values 41.69/41.67/41.68/41.67,
THD 16.72/16.95/8.81/8.43 percent unchanged across Fig7/8. Source 16 pole
pairs and 400rpm imply 106.6667Hz electrical, 800rpm 213.3333Hz. If,
and only if, each displayed .1-order spacing were a contiguous raw FFT
bin at stated 10kHz sampling, bin spacing 10.6667Hz and duration .09375s
yield fractional N=937.5, not admissible integer FFT length. No conclusion
on zero padding, interpolation, omitted frequency grid or original window.
Three independent 10kHz plot-interpolation control windows at stated
start .2s (937/938 points) and .14s (1500 points) have dominant bin
10/10/16 =106.7236/106.6098/106.6667Hz; 1500 is a distinct bin grid
6.6667Hz (0.0625 order), not the displayed 0.1 order. 937/938 do not
round to 106.67Hz as a raw dominant bin.

48 fixed 93.75ms display windows (six start times .12,.16,.2,.4,.45,.5s
per panel); each 4096 time-spaced interpolation points, not raw source
samples. For repeated x, use first/last stored ordinate and their mean
separately; all 144 branches return bin10 in pre-step windows and bin20
post-step. Direct complex DFT checks selected bin magnitude against NumPy
rFFT (including 24 secondary windows ×3 branches), max relative
difference <4.24e-16. Centered 31-point moving-average sign counts:
typically 20/40, preserve 19 at ESO first pre-step last-ordinate branch
and 39 at MFPCC first post-step across all policies. Sign count is not
exact cycle determination. Source Fig7 speed rises 400→800rpm at
0.3–0.305s, Fig8 caption/body 400rpm maintained with 10→13Nm load;
both displayed post-step phase geometries nevertheless give 213.33Hz
dominant. These are paired displayed traces, not raw experiment
identity, corrected captions, author error, or physical simulation.

Actual source receipt verification requires optional PyMuPDF. Trusted
interpreter, exact source/dependencies and no concurrent modification;
atomic no-overwrite output and verify-only byte replay.
