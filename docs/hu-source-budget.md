# Hu fixed24 FSCD: Table III/IV and Fig16 execution-load evidence

DOI [10.1109/TTE.2025.3619989](https://doi.org/10.1109/TTE.2025.3619989);
institutional [accepted manuscript](https://ira.lib.polyu.edu.hk/bitstream/10397/116302/1/Hu_Digital_Current_Control.pdf),
12 pages, exact 4,287,763-byte SHA256
785cbaadc2ccc0520bf99ac14cf90da2f4a531fa864be0dd7e69eea1be5c02f6.
Operator-local only, no source PDF/plot or traces redistributed. Distinct
new evidence from previously retained Fig13/14 current-response gates.
No author firmware, physical bridge or HIL execution.

Table III contains eight source experimental THD values, including 1.98–2.03%
at 25 kHz and 4.11–4.16% at 10 kHz, each .05 percentage-point range.
These are the source measurements, not our simulated THD or an uncertainty
bound. The relation n*fs = 2*fsw holds for all eight source configurations.
Table IV reports ten **average** execution times (6.95–11.8 us) on TMS320F28388D,
200 MHz (~1390–2360 equivalent cycles). It does not report WCET or full
ADC/PWM/interrupt latency, and says m does not affect their execution time.
Joining average times from Table IV with Table III rates is an arithmetic
engineering estimate, not measured utilization in Table III.

Fig16 actual marker paths are vector graphics in the exact PDF page10; pick the
two marker colors and marker geometry (circle bounding center, triangle
centroid), exclude legend by valid 5-kHz marker x grid, and use visible
0–50 kHz/0–80% vector axes. Each of 10 points per series compared to
source-table-derived load. Conventional source comparison assumes 6.95 us
per execution; its one-sample/one-update wording does not state a full vs
half carrier execution epoch unambiguously. One-per-full-cycle reading
misses all ten blue markers (max34.750 pp). Two-per-cycle reading
and proposed 10 kHz fixed sample reproduce all 20 markers within a
conservative ±0.75-point geometry guard (~0.785 pp), center max .0451 pp.
At 50 kHz proposed11.8% vs blue69.5%; one-per-cycle baseline would instead
be34.75%. At 5 and 10 kHz the proposed is not cheaper under the one-per-cycle
baseline. The observed figure is not a separate hardware utilization
measurement; no criticism of author implementation or other control schemes.

Native OEAL arithmetic and independent Decimal (203 evaluated cases) cover
Table III, both baseline interpretations, proposed load, and 165 conditional
delay slots (all 1<=m<=n, n1–10, synthetic overhead0/2/5 us). For fixed
sample100 us, Th=100/n us, computation deadline m*Th: n9,10 m1 exceed
their average deadline even with no added overhead (−0.189, −1.8 us).
At n10 m2 average slack8.2 us, but an actual safety/deadline guarantee
requires WCET, ADC/ISR and PWM latch timing. The 0/2/5us hypothetical
overhead yields 2/3/4 missed-average-deadline cases respectively out of 55 each.
Not a claim that author actually exercised unsupported m or missed a latch.

```bash
PYTHONPATH=src:. python -m benchmarks.hu_source_budget --pdf "$PDF" --out "$RESULT"
PYTHONPATH=src:. python -m benchmarks.hu_source_budget --pdf "$PDF" --out "$RESULT" --verify-only
```

Requires local pdftotext and optional PyMuPDF for vector evidence; no SciPy.
Source table calculations run without PyMuPDF. No full paper or hardware
acceptance.
