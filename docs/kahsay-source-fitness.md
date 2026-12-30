# Kahsay fixed24: original source fitness selection and repeatability display

Exact CC BY 4.0 publisher PDF [10.3390/en18081914](https://www.mdpi.com/1996-1073/18/8/1914),
24 pages, 5,005,851 bytes, SHA256
26914bffd78daa5ec7837e430ae8458cb72184c2aea5be4de000261f25fc17a2.
Original Tables 2–4, pp13–14, compare 10 objective functions at load
time constants .285/.570/.855s. All 30 rows / 120 error values and repeated
optimization elapsed-time entries match actual PDF text, independently
transcribed as integers in units 1e-4. Existing E-track f7 table and
Table5 f5/f7/f9 gain constants match without rerunning the conditional
native model. Previous Fig9/10 port and Fig12 experimental diagnostics
are separate.

Eq25 is the mean absolute difference in outputs relative to a direct
feedback model, not ordinary reference tracking error, physical torque
limits, or optimizer convergence value. No underlying per-sample data,
parameter seeds, repeat-run statistics or author BiOA replay are available.
The source data statement provides the article itself. No external author
outreach or original waveform redistribution.

Pareto comparisons minimize all four displayed errors independently, not
a weighted sum across physically different quantities. At nominal T2 sole
center Pareto candidate f1; half-last-digit independent rounding intervals
retain f1 and f3 if dominance must be guaranteed. At twice nominal f5/f7;
at triple f5/f7/f8, robust worst case over these three points also f5/f7/f8.
Worst-case f7 dominates f9 across all four columns but not all 12 original
coordinates (f9 has smaller nominal torque errors). All-12-coordinate
front is f1/f2/f3/f4/f5/f7/f8/f9. This is not a global robustness proof
for unmeasured intermediate or larger T2. At triple, f8 has smaller shaft
and motor torque deviations than f7 but larger speed deviations; f5 has
smallest speed deviations, not minimum torque deviation. Authors selected
f7 after selecting f5/f7/f9; not contradicted by these alternative
objectives. The repeated offline elapsed-time column is not controller
WCET or three independent runtime measurements.

Original Fig7 (p13, xrefs396 and397) shows Eq17 (f3) boxplots after 10 runs
according to source prose. Extract only red stroke position with 3 color
thresholds, ±1px on two y-axis ticks and stroke endpoints; max strokes
5–6 pixels tall. A visible line does not recover 10 independent run values,
quantiles or nonzero variance below resolution, and Fig7 is not Table5
f5/f7/f9. Keep this independent from source-reported optimizer performance.

    PYTHONPATH=src:. python -m benchmarks.kahsay_source_fitness --source-pdf "$OEAL_KAHSAY_PDF" --out result.json
    PYTHONPATH=src:. python -m benchmarks.kahsay_source_fitness --source-pdf "$OEAL_KAHSAY_PDF" --out result.json --verify-only

Fresh canonical local output only; no overwrite, verify-only no writes.
No raw samples, hardware or full scientific acceptance.
