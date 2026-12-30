# Sun fixed24 source reported metrics and Fig7/8 display identity

DOI 10.1109/TIE.2025.3552258, IEEE TIE 72(10), 9866–9875.
Exact user-supplied final article PDF 6,566,355 bytes, SHA256
9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17.
Use only an authorized operator-local copy. No publication graphics,
coordinate sequences, PDF, original traces or source text are redistributed.
Prior mathematical and conditional native controller evidence remain separate.

Inspect PDF pages6–8 (printed 9871–9873). Twenty source chart annotations
(Figs7,8,10,11,12 four methods: fundamental scalar/frequency, THD and
fifth/seventh Mag) were manually read from page renders because figure
labels are outlined glyphs. Table II/III extracted actual text matches
independent visual transcription. Frequency printed 106.67/266.67Hz
matches 16 pole pairs at 400/1000 rpm, not necessarily actual speed
or raw FFT window. "Mag" units/denominator unavailable; preserve those
labels separately from THD percentages. Source current raw data absent.

Fig7 speed-step condition: 400→800rpm at .3–.305s, 10Nm;
Fig8 load-step condition: 400rpm held, 10→13Nm at .3s. Source prose says
THD decreases as load increases. Nevertheless all four Fig7 and Fig8
printed spectral label tuples equal exactly, no printed THD difference.
Inspect four phase-current blue vector paths per visible figure position.
The right figure has four repeated internal path objects in the PDF,
deduplicated by exact array equality; these do not count as extra
panels or acquisitions. Translate each path by its first point, no
fitting/resampling. First three pairs have equal vertex counts,
8016/8060/8056; last 7869/7868. Independent prefix/suffix residual
checks reveal one omitted collinear vertex at index2338, distance to
line3.14e-7pt. Maximum translated coordinate gap .00104pt, under .002pt
PDF coordinate guard. This is displayed vector geometry, not physical
sample data. Distinct figure captions/conditions and substantially identical
graphics cannot establish independent acquisitions or load-related THD
improvement. Do not infer whether the author actually reused measurements,
or assert error or misconduct.

All five printed THD comparisons proposed vs MFPCC-ESO lower
(.38/.38/.03/.61/.71 percentage points). The 7th Mag increases
under Fig10/11/12 by .0687/.0113/.0848 even while displayed THD decreases.
Figure7/8 comparison duplicates and is not independent. Fig11/12 captions
call experiments while prose calls simulations; keep source boundary
ambiguous and do not choose implementation provenance. Captions map Fig11
to 200% Ldq and Fig12 to 50% Ldq; the prose gives 50% then 200%
respectively after naming both figures and d/q axes. Its referent is
ambiguous. Preserve caption/figure-order mapping, not an inference about
the actual operations or parameter settings. Table III 200%
Ldq MPCC iqError table .1179A differs from prose .0179A (difference .1A).
At 50%, proposed minus ESO q ripple +.2390A, q error +.0091A despite
d-axis improvements. Metrics source names sigma/idError/iqError; exact
windows/statistic definitions unknown. Table II computing times
32.7/38.5/34.2/34.4us at 100us control period imply corresponding percent
of period; not WCET/hardware timing verification. No original numeric
full-loop or hardware claim; no native synthetic reruns.

    PYTHONPATH=src:. python -m benchmarks.sun_source_metrics --source-pdf "$OEAL_SUN_PDF" --out result.json
    PYTHONPATH=src:. python -m benchmarks.sun_source_metrics --source-pdf "$OEAL_SUN_PDF" --out result.json --verify-only

Fresh canonical operator-local path; no overwrite, verify-only no write.
