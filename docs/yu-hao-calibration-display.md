# Yu/Hao fixture residuals: source-display comparison only

Yu and Hao, Scientific Reports 12:21742, DOI 10.1038/s41598-022-25683-4.
Official publisher PNG Fig13/14/15, exact SHA/size/dimensions in runner.
Source p16 CC BY 4.0 attribution
https://creativecommons.org/licenses/by/4.0/ (author prepared figures).
Original source PDF bytes not recovered; author raw data request-only,
no outreach. Original images remain private. This diagnostic does not
reproduce raw measurement points, reducer stiffness, calibration fits,
B-spline/RBF weights, actual fixture rigidity, or independent hardware.
Existing 4428 synthetic static interval calculations not repeated.

Source §Verification uses fixture calibration device in place of
reducer and re-loads the calibrated apparatus, Fig13 MSIS and Fig14
MSOS after proposed IBSCF-GDPSO-RBF correction; Fig15 MSOS after
polynomial and B-spline alternatives. Source reports ±1 and ±2 angular
seconds respectively. These are not actual reducer-angle error bounds,
reproducibility, statistical confidence or full uncertainty budget.
The curves are only published positive loading torque, not complete
clockwise/counterclockwise/three repeated raw tests.

Use fixed interior crop x127..1257 for all, y22..315/296 or Fig15
y62..296 to exclude legend/axis borders. Three predeclared RGB thresholds
per stroke; Fig13 dark teal/black, Fig14/15 teal, Fig15 purple.
Report coverage and maximum selected ink-width per column, not a
complete digitized trajectory. Per-column median centers and all selected
stroke extrema are independent views of the displayed image. Crop and
threshold may omit endpoints/occluded or weak columns; do not infer
unseen extrema or claim the entire source data meet a bound.
Manually registered labeled y tick centers (not border extrema) use
top20/bottom317 Figure13, top20/bottom299 Figures14/15, with displayed
ranges +4..−1, +4..−1, +20..−5 arcsec respectively. Perturb endpoints
independently by ±2 and ±4 pixels; union over thresholds.
X calibration uses endpoint markers and interior labeled ticks separately
to avoid silently extending the uneven last MSOS tick; x endpoints
perturbed similarly. Peak torque interval is visible display only.

Wide ±4px axis and color stroke peak absolute intervals:
- Fig13 MSIS proposed 0.969697–1.121212 arcsec. Narrow stroke
  1.003367–1.087542, narrow center .961279–1.037037. The reported 1
  arcsec may agree with center/wide stroke; not provably an exceedance
  of raw magnitude from visible ink.
- Fig14 MSOS proposed 1.724014–1.903226 arcsec, below printed2 in
  covered visible region, not guaranteed maximum of raw acquisition.
- Fig15 B-spline 8.620072–9.426523, polynomial15.340502–16.236559
  arcsec. Separation from proposed robust to listed display variants.

Common MSOS equal-interior-column statistics use three thresholds
and five horizontal alignments −2..2px (15 masks,934–1050 of1131
columns); no interpolation, extrapolation, raw time/sample weighting
or lag fitting. Center display RMS proposed .683949–.713083 arcsec,
spline/proposed ratio4.9724–4.9844 and polynomial/proposed9.342–9.410.
Independent finite ±4px y-axis corner sensitivity gives
4.654–5.324 and8.806–9.953, respectively. These are descriptive
equally weighted displayed positions, NOT paper-record RMSE or proof
of tested relative accuracy. On their distinct vertical scales (5
vs25 arcsec full y spans), Fig14 vs Fig15 B-spline has normalized
shape RMS .002964–.005453 (wide independent finite axis corners
.002881–.029938). This is close visible geometry only, not proof of
identical raw curves, shared data, author reuse or error.
Negative evidence/limitations preserved; no synthetic reducer dynamics
or new scientific gate promotion. No source raw/image export.

    PYTHONPATH=src:. python -m benchmarks.yu_hao_calibration_display /absolute/private/source --output /absolute/private/fresh.json
    # --verify-only checks exact existing result

Optional Pillow for PNG decoding; minimal environment validates image
hashes and independent calibration arithmetic, with no image decode.
Atomic output outside checkout and input directory.
