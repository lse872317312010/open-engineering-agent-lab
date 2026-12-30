# Hu fixed24 Fig.15: exact source vector-frequency display vs archived replay

Existing DOI 10.1109/TTE.2025.3619989. Exact 12-page accepted manuscript,
4,287,763 B, SHA256 785cbaadc2ccc0520bf99ac14cf90da2f4a531fa864be0dd7e69eea1be5c02f6.
Institutional personal-use-only source; keep PDF, source charts and numeric
source excerpts local; no source waveform reconstructed or redistributed.
Original publisher VOR and author raw ADC / terminal voltages unavailable.
Existing Fig13 holdout and whole prior AB R3 replay remain unchanged.

Operator-local historical user-owned `OEAL-AB-R3-results.html` (7,709,984 B,
SHA 2b0b0243af6b6fd95b1e2836f5ab9bfa3cac697601bbf9a3161023ef22b2e967)
and 261 B original SHA256SUMS file
516e482d6546498ef6597fcf569ff41e4408ab32c850da89dcb8c710fc1c3e4a.
HTML read only as bounded text; four original 211-row Fig15 m=1..4 time
CSV members and 301-row frequency CSVs decoded as bytes and pinned
against their original displayed member hashes. HTML is never executed.

```sh
PYTHONPATH=src:. python -m benchmarks.hu_fig15_vector_archive --pdf /absolute/local/hu.pdf --archive-root /absolute/local/r3-archive --out /fresh/result.json
PYTHONPATH=src:. python -m benchmarks.hu_fig15_vector_archive --pdf /absolute/local/hu.pdf --archive-root /absolute/local/r3-archive --verify-only /fresh/result.json
```

Run with pdftotext and optional PyMuPDF (source vector step only). No original
or new native plant run. Existing archived conditional OEAL model has
n=4, m=1..4, Ts=200µs, Th=50µs, fsw=10kHz, K=.3, αA=.2.
Both active q-voltage words receive virtual +20V from 2ms onward;
the injected duration, timing and flux (.03 Wb synthetic) in the archive
are assumptions. Current increments from sample10 onward divided by 20j
and independent direct finite signed DFT (first impulse at Ts) match archived
magnitude at 301 frequency bins per case. DFT max discrepancy 3.61e−16 A/V;
archived native/analytic magnitude discrepancy max1.44e−13 A/V.
This reuses real prior numerical experiments; not author hardware traces.

## Figure identity and scope

On PDF p9, Fig.15 caption/prose describes virtual q-voltage disturbance
current responses, yet the adjacent vector chart has signed numeric ticks
−1500,…,1500 and −30,…,−10 (outline subpath counts retained), consistent with
the prior R3 signed-frequency/decibel reading. Four color-linked legend
entries m1–4 and eight signed path halves are identified; the axis-title
glyphs are vector outlines, not text-extractable labels. Treat chart values
as **conditional frequency-display targets**, not measured or reconstructed
author current response or confirmed author transfer identification.
No claim that this is author Fig15 time response. No raster accessed or
created; no plot re-created. Only selected local source numeric intervals.

Predeclare ±250/500/750/1000/1250/1450 for each m. Primary y uncertainty
half 1-point source stroke, axis anchors ±.25pt, x aperture ±.75pt.
Wide full 1pt stroke + axis anchors ±.5pt, x aperture ±1.5pt, independent
axis corner uncertainty. Any interval touching plotted −30 floor or unclear
support is unresolved, not observed zero/measurement. Of 48 points,
42 readable (3 floor censored, 3 missing support). Only 6 narrow and 19
wide overlap archived DFT, leaving 23 wide misses. Peak amplitude wide
overlap only 3/8; displayed m1<m2<m3<m4 ordering robust across both signed
halves including wide intervals, and agrees with archived ordering.
Near-peak x support uses all displayed polyline portions within 2 points
of top (linear intersection, wide x/axis uncertainty), not actual continuous
FRF peak estimate; all 8 archived grid peaks overlap these broad bands.
Retain misses, not tune model or pretend a recovered measurement.

No inferred actual author ADC/clock, bus/injection application, spectral
measurement or phase, no independent hardware or full paper scientific acceptance.
