# Yuan PIN fixed24: original Fig13 source spectral display

Exact institutional accepted manuscript DOI [10.1109/TIE.2025.3567673](https://doi.org/10.1109/TIE.2025.3567673),
[Polyu original PDF](https://ira.lib.polyu.edu.hk/bitstream/10397/118336/1/Yuan_High_Damped_Digital.pdf),
11 pages 7,503,018 bytes, SHA256
57f002de7fcaef7a4af2ee404d61f52983da3fe3e3e0b579d5a6f98e80c028e5.
Exact embedded original Fig13 page9 xref596 RGB1359×3038,
1950bbcc097383aebe55189767be4694696e8a18f56c535e4fbd17679b19f2de.
Existing Fig12 speed aperture and conditional native response are unchanged.
Source section D gives 400→900rpm load machine command, d/q ref 0/3A,
L×1.5, R×2, flux×1.5. Fig13 is experimental source display only; original
acquisition interval, window FFT length, bin scaling, reference component
and cross-method shared denominator not established.

Calibrate each panel separately to printed x=0,1000Hz and y=0,100% ticks.
The visible bar centers align to a hypothesized 12Hz display grid (84
positions, 0 to 996Hz); this is not recovered DFT sample spacing.
Three blue color thresholds, three local x registrations ±1px, each
requires at least three colored pixels; no adjacent bar reconstruction.
The y tick pair shifts independently ±1px; aperture stroke location ±2px.
Require all nine variants; unsupported positions are unresolved, not zero.
Report 36 selected display bars, counts and comparisons, not complete
waveform or raw curve export. Bounds are conditional geometry sensitivity,
not a statistical uncertainty of actual spectrum.

All four charts highest resolved displayed bin near72Hz, respective
intervals 463.11–480.51%, 500.91–521.70%, 434.75–450.20% and
325.43–334.32%; the visible 60Hz bar intervals contain 100% in every
panel. Method4 normalized dominant ratios relative to Methods1/2/3 are
67.73–72.19%, 62.38–66.74%, 72.29–76.90%. The conspicuous peak is not
established as the physical fundamental by these plots. It is inappropriate
to infer amperes or THD from their normalized axis without author data.

Among >200Hz display grid positions, Method4 lower/higher/overlap/unresolved
counts versus Method1 21/3/18/25; vs Method2 25/1/23/18; vs Method3 21/3/21/22.
Low band 12–192Hz counts similarly reported. Negative controls: visible
Method4 36Hz exceeds Methods1/2, 336Hz exceeds Method3, 660Hz exceeds all
three under guards; therefore not all normalized bins are smaller.
These are displayed relative magnitudes only, with possible different
normalization denominators; not an accusation against the article's
qualitative finding of reduced high-frequency oscillation. No claim of
energy reduction, spectral leakage removal, exact raw FFT or hardware
validation. No raw data or original image redistributed.

    PYTHONPATH=src:. python -m benchmarks.yuan_source_spectrum --source-pdf "$OEAL_YUAN_PDF" --out result.json
    PYTHONPATH=src:. python -m benchmarks.yuan_source_spectrum --source-pdf "$OEAL_YUAN_PDF" --out result.json --verify-only

Fresh canonical operator-local path only; no overwrite, verify-only no writes.
