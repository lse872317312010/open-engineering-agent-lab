# Lan Fig15/17: published frequency-display and Eq21 comparison

Fixed24 Lan DOI [10.3390/en18164306](https://doi.org/10.3390/en18164306),
CC BY 4.0 exact VOR (19 pages, 5,169,302 bytes), original publisher
PDF SHA 187b02d6bc51cc2673aee1e92a7e82674787e7cf6fde051478383c28b24a6cd1.
No original source or vector coordinates are distributed.

```sh
PYTHONPATH=src:. python -m benchmarks.lan_source_bode \
  --source-pdf /authorized/source.pdf --out /local/fresh
PYTHONPATH=src:. python -m benchmarks.lan_source_bode \
  --source-pdf /authorized/source.pdf --out /local/fresh --verify-only
```

Source §3.3 states 10 kHz switching and sampling, nominal TΣ=100 µs,
and Motor 1 identified TΣS=100.32 µs (Motor 2 is separate). Source
§4.2 describes three smoothed FRFs and normalized gain adjustment;
raw FFT, filter parameters, original ADC/current timing and actual
adjusted R/L are absent. Exact source pages 15/16 Fig15/17 give red,
blue and green legend swatches and six open-loop magnitude and six
closed-loop magnitude paths. Tables4/5 supply corresponding printed
cutoffs/bandwidths. This diagnostic preserves existing Fig6 and native
sweep evidence, does not repeat them.

Use the actual source 100/1000 Hz grid coordinates, log-frequency axes,
0 dB open-loop grid line and -3 dB closed-loop source marked line.
Separately compute exact -10log10(2) dB via local axis scale from the
0/-3 dB marks. Clip each individual line segment to the threshold
strip; repeated-x and multiple contacts retained; the recorded hull
is the outer frequency interval, not a unique crossing or evidence
that all interior points intersect. Fig15 red quads are clipped at the
far-right boundary and verified outside each tested threshold strip;
no missing path is filled. Independent ±.5/.75/1.5 pt allowances on
threshold, crossing position and each labeled tick account for stroke
and calibration sensitivity (engineering choices, not statistical
confidence). Printed scalar rounding ±.05 Hz. At ±.5pt all six unity
metrics and three of six bandwidths overlap; at ±.75pt only Fig15
adjusted bandwidth remains outside; all 12 overlap at ±1.5pt. Narrow
mismatches cannot establish author error, original unfiltered crossings,
or actual experimental methodology.

Eq21 under exact pole-zero cancellation gives open-loop unity
frequency gamma/(2πTΣS); with TΣ nominal 100 µs, TΣS 100.32 µs,
closed-loop |G|²=1/(1+x²−2x sin(ωTΣ)), x=ωTΣS/gamma. First descending
half-power crossing obtained by a 5 Hz search then bisection; independent
complex open-loop expression agrees ≤6.67e−16 on selected frequencies.
Gamma .35/.5/.65 predicts unity 555.265/793.236/1031.207 Hz and
half-power 948.376/1780.496/2489.516 Hz. Source prints
764.6/1186.4/1623.8 and 810.4/1446.5/1843.0 Hz. The equivalent
design-delay quantities inferred ONLY from the reported unity
frequencies are approximately 72.854/67.075/63.709 µs; their
printed-rounding intervals are disjoint. These are gain-delay
equivalents under exact cancellation, not direct measured delay or
proof that R/L cancellation, sampling or source implementation is
incorrect. No raw or independent hardware validation, full paper
reproduction, or native admission claimed.
