# Zhao 2026 original display-only evidence

DOI 10.3390/machines14091041, exact lawful publisher PDF (CC BY,
25 pages, 9,194,166 bytes) plus PPM pages 20 and 22 at 180 dpi, rendered
using Poppler: pdftoppm -f 20 -l 20 -r 180 source.pdf raw, likewise page 22.
No source PDF/figures bundled. Strict native intake rejects 20 embedded
control characters; preserve exact raw extraction digest, page/offset
and code points. No OCR, silent cleaning, or reconstructed source.

    PYTHONPATH=src:. python -m benchmarks.zhao_hold_source_display --pdf /local/source.pdf --pages /local --output /local/new.json

Existing source-specific observer-voltage/native model remains unchanged;
this complementary gate uses author original displayed data only.
Fig13(a) color masks and axes measure visible minima and conservative
3/6-pixel reentry intervals to 980 rpm (2% of 1000 rpm). Source
visualization is 45-ms moving-average speed; source recovery metric
requires 50-ms continuous stay and is separately aggregated from three
raw records. We do not interpolate missing dashed-path points or
equate visible pointwise reentry with continuous raw recovery.

Visible drops 54.819/47.100/41.707 rpm are compatible with reported
means 55.04/47.51/42.30 within 3 px. Conservative 6-pixel displayed
reentry bounds B [1.000,1.058]s, RTLS [.581,.654]s, E [.531,.603]s,
all earlier than independently reported record mean recovery
1.364/.867/.827s. This is an unresolved comparison between different
visualization/measurement scopes, not an author error claim.

Fig16 local state and current masks independently bound HOLD onset,
end and measured current zero. 3 px yields onset [.913,.923]s,
end [1.076,1.085]s, duration [.1539,.1716]s, current zero
[.9279,.9383]s; includes source .920/1.080/.16/.934.
The minimum source HOLD is 16 slow updates at 100 Hz, with 0.3 A
release threshold and two consecutive qualified updates. No health
sequence or raw register samples are given, so eligibility and exact
clock edges are unverified. Source Eq30 stored register change is
zero during HOLD; the source explicitly permits display/readout
quantization. Visible voltage center is .61432 V, span about 53 µV,
3-pixel guard80 µV, insufficient to resolve the labeled40 µV max
sample-to-sample change. No promise of waveform or raw-register
reconstruction. Source Fig14 phase-current THD₂:₂₀ (harmonics 2–20 only, not full-spectrum)
reports 5.94/4.26/3.14%; these are not recomputed by this diagnostic.
No author ASMO/PLL, hardware or full scientific
acceptance. Actual display comparison only.
