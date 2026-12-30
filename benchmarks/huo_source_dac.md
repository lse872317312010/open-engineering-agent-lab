# Huo Fig. 11/12 DAC display: experimental phase versus magnitude

Requires exact authorized journal PDF of Huo et al.,
DOI [10.15938/j.emc.2024.09.014](https://doi.org/10.15938/j.emc.2024.09.014),
8 pages, SHA matching the existing source binding. The journal's normal
open-access download reports IsOA and DownLoad true and returns success.
No redistribution license is asserted. No original PDF, figures or
raw reconstructed waveform is included. NumPy, local Poppler pdfimages
and optional Pillow are required for this offline source diagnostic.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.huo_source_dac \
    --source-pdf /authorized/source.pdf --out /local/fresh-output
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.huo_source_dac \
    --source-pdf /authorized/source.pdf --out /local/fresh-output --verify-only
```

The exact original page 7 / printed p168 embedded CMYK figure
rasters are converted to RGB and identity-checked. There are 12
horizontal and 8 vertical divisions. Fig. 11 reports 250/300 Hz
reference sine tests and Fig. 12 compares 712/1250 Hz. The source
describes controller DAC output, 1.1625 A reference amplitude, 50 μs
control period and STM32G431/20 kHz switching. Reference yellow and
feedback teal visible trace representatives use three thresholds,
three horizontal trims, median and midpoint and nominal/ref-fit
frequency branches; that is 36 variants per panel. The local signal
band avoids scope icons and annotations. We record coverage, visible
ink spans, amplitude fit and independent normal-equation parity.

The phase/gain guards add conservative ±4 pixel localization and
amplitude allowance to the variant envelope. They are *display*
sensitivity, not statistical confidence, true DAC gain, exact phase
measurement or original raw FRF. High-frequency ripple and color
overdraw make median and midpoint imperfect. Missing coverage is
rejected. Some printed phase values are outside the display-derived
guard; no claim of source error, since the actual data and scope
phase algorithm/filters are unavailable.

The key result is that the experimental 712/1250 Hz bandwidth
statement in the paper uses phase lag near 45 degrees. The visible
figure's fundamental gain relative to the lower-frequency trials is
not consistent with a default interpretation of those two points as
the -3 dB magnitude crossings under the display guard. DC gain is
not supplied or inferred, and the separate true magnitude bandwidth
cannot be recovered from these screenshots.

Optional `--with-native` reuses the exact existing
`ab8_huo_lift` pinned model/native implementation (requires SciPy)
on one predeclared old-grid setting R=.2Ω, L=.5mH, delay15us,
w=2π1250, increment .5; comparison at the original 712/1250Hz
conditions only. Existing small-signal, locked-shaft, synthetic
48V and 1 A tangent normalization assumptions remain, not actual
source 1.1625A or author motor/PI/gain identification. Single,
axis-restored and printed-literal branches are independently
checked against the lifted model. Retain visible gain/phase failures.
No fitting, new controller algorithm, hardware admission or
claim of original numerical reproduction. Use the same flag for
verify-only replay of that mode.
