# Zhang Hall Fig24 dynamic aperture: displayed cursor/step versus causal fit

Existing DOI 10.1109/TIE.2025.3645483, University of Bath accepted
manuscript (not VOR), 14 pages including repository cover, 1,647,863 B,
SHA-256 4828b92f6dfb0cc33aafbe6964921b5b5bd46b68420465b31eeafe2806344273.
Source original remains local. Prior `frontier_zhang_hall` static phasor
and Fig23 verification separate; this is a Fig24 dynamic aperture
diagnostic, not original MCCF/PLL or motor control replay.

Exact PDF page 11 (zero-based page10), embedded source RGB xref281
592×262 q and xref283 577×256 d, SHA pinned. The transform has negative
vertical scale; display zoom is image raw rows 24–133 (q), 23–130 (d).
Ten horizontal divisions and eight vertical divisions from the source
grid; 2 ms/div zoom, 10 A/div q and 5 A/div d. AAM source Fig24 vector
cursor lines and exact embedded raster frame are calibrated together;
±0.5 pt per vector registration and ±1 raw pixel each frame edge.
q cursor 4.60544ms [4.49385,4.71780], d 4.82220ms [4.70711,4.93810];
the printed 4.6/4.8ms both included. This is display resolution, not ADC
sample timing or a statistical confidence interval.

Color-select independent blue/magenta (q estimate/reference) or green/red
(d estimate/reference), clip to narrow zoom y bands, aggregate the
pre-step x40–105, cursor ±3px, and late x460–540 supports. Keep medians
and entire ink support plus 1 or 2 pixel registration uncertainty.
Positive directed magnitudes (d command negative, sign reversed for
ratios). Source reference step versus actual displayed final plateau
are different normalizations. At cursors q center own/ref .833/.833,
d .692/.600; both conservative progress intervals include .9 at both
guards, and command amplitudes 7.5/6A are inside both step magnitude
bands. Coarse image/overlap cannot independently resolve precise
90% crossing or source error. No original raw data or waveform
reconstruction. Source time annotation is not exact acquisition timing.

Source separate q command +7.5 A and d −6 A at fixed600 rpm, 5 pole
pairs (50Hz electrical), source 10kHz interrupts. 46/48 nominal
samples from reported 4.6/4.8ms **not** inferred author filter lengths.
A causal diagnostic trailing aperture includes current sample only
(no look-ahead); first/last samples span 4.5/4.7ms and 81/84.6 electrical
degrees. Reuse conditional normalized signal coefficient .00337,
baseline .4 and fixed relative phase .27rad from the prior static
model, not actual measured Hall units or gains. Each axis begins at
ideal zero current, steps instantly (no actual electrical plant,
voltage, current-loop gains or filtering inferred). Previous source
compiler Eq10/11/23 inverse, native Clarke/Park and independent complex
spatial transform; temporal cosine/sine/DC fit via lstsq independently
checked by eliminating DC and solving centered 2x2 normal equations.
The phasor model fits a constant amplitude over the aperture, so a
true step violates its stationarity assumption. Each branch uses
known angle; no author angle estimator.

Ten conditional branches: each axis ideal, illustrative offsets, anti
previous-epoch angle only, both previous-epoch angles, and zero speed
known angle. 1,420 scored samples each instantaneous/causal spatial
mean; 1,136 valid temporal windows, 284 zero-speed temporal rank1
rejections. Full-rank condition ~24.57/22.48; spatial independent
mean/projection parity <3e-16 signal, temporal centered independent
reference <2e-15 signal, inverse compiler/reference <7e-14 A.
Instant ideal first 90% at same step sample (timestamp zero);
causal spatial mean at 4.1/4.3ms; temporal fit at2.5/2.6ms, but
peak directed progress1.970/1.857, max error14.775/11.141A and
cross-axis8.835/6.736A. Fast first crossing does not establish
better estimation. Settled DC offsets rejected by temporal fit,
but transient overshoot persists. Anti-only previous angle yields
q terminal11.2246 instead7.5A, d false q3.9167A; same shift applied
to both cancels in relative phase. This is angle-argument mismatch,
not actual sensor delay. At standstill known-angle spatial oracle
still works while temporal DC-separated fit rejects rank1. Source
hardware measurements, MCCF/PLL gains, actual PI/plant, ADC/Hall
aperture, data and propagation unknown. No author full FOC or
hardware replay, scientific acceptance, or source-error assertion.

Operator-local canonical input and distinct output only. Trusted
nonconcurrent local workspace, single bounded derived output, exclusive
stage/complete-write/fsync/no-overwrite hard link, cleanup and verify-only
byte check. Not concurrent hostile rename/power-loss proof. Optional
PyMuPDF for exact source graphics only; absent decoder explicitly skips
actual source test, no partial source evidence.

```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.zhang_hall_dynamic_aperture \
 --pdf /absolute/authorized/aam.pdf --output /separate/absolute/result.json
# add --verify-only to compare exact bytes
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:.:tests \
 OEAL_ZHANG_HALL_DYNAMIC_PDF=/absolute/authorized/aam.pdf \
 OEAL_ZHANG_HALL_DYNAMIC_RESULT=/separate/absolute/result.json \
 python -m unittest test_zhang_hall_dynamic_aperture
```
