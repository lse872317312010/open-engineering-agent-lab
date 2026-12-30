# Liu fixed24 Tests 2–4 source metric and reference boundary

Existing DOI 10.3390/en17122974, exact 18-page publisher VOR CC BY 4.0,
3,120,671 bytes SHA f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064.
Distinct from the Test 1 full-history averaged FOC and prior 22-case Track E,
this source-display gate reads only vector line geometry in Fig4–6 of PDF
pages 10–12 and compares the nine printed Table5–7 peak/settling entries.
No raster/OCR, raw source or vector coordinates distributed. This is not
an independent native controller replay or author's original simulation.

Source §4: Test2 sinusoid as Test1, load0→3Nm at8s, multipliers J×3,
flux×1.1, B×6. Tests3/4 Eq14 second-order reference 30/(s²+11s+30),
360° periodic step described as period5s; load3→.5Nm at13s; Test3 uses
Test1 multipliers J×1.5/flux×.9/B×2, Test4 Test2 multipliers. Source
explicit settling tolerance ±.1° (Test1 adopted for Tests2–4); actual
settling detection algorithm, raw samples and clock remain unavailable.

Use exact per-page indices, line widths, color legend, path counts, axis
calibration and continuous line segment identity; preserve equal-x and
minor reverse segments without sorting or inventing sample chronology.
Piecewise-linear visible ink extrema and last excursion crossings from
load event to next reference edge (8→10s or 13→15s), plus full displayed
suffix to10/19s, evaluated under two explicitly conditional aperture
budgets ±.35/.60 PDF points (stroke radius .227pt plus guard); x guard
applied to crossing time and y guard to threshold. Source rounding ±.005
on printed values. Not a statistical bound or guarantee about hidden
samples. All nine local peak and settling entries overlap both guards.
All six Test2/3 full suffix settling comparisons overlap. Test4 full suffix
settling does not: after reference edge15s, full last-excursion intervals
at .35pt 2.0376–2.0991, 2.0336–2.0901, 2.0247–2.0901s relative to13s;
local pre-edge intervals 1.0019–1.0926, .6502–.7222, .4896–.5599s contain
printed1.06/.69/.53s. Source Table7 is therefore compatible with the local
load recovery metric, not a permanent guarantee to the displayed end.
No inference of the author's precise metric implementation.

For Fig5/6 red Reference paths, separate disjoint point apertures at
13 declared times per figure, including after10/15s reference edges.
Evaluate both prior OEAL reference candidates (5s edge spacing vs literal
5s full period) against an independent Eq14 convolution sum; both match
existing analytic recurrence within1e-9°; 5s edges 26/26 display overlaps,
literal full period10/26. This supports the former conditional command
interpretation without reconstructing source trajectories. Keep old
alternate branch and actual clock unknown. This is a source numerical
compatibility result, not full scientific/hardware acceptance.

```
PYTHONPATH=src:. python -m benchmarks.liu_source_test234_metrics --pdf /authorized/exact.pdf --output /local/fresh.json
OEAL_LIU_TEST234_PDF=/authorized/exact.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_liu_source_test234_metrics.py
```

Requires optional PyMuPDF only for vector extraction; pure metric and
private result projection do not require it. Exact prior Track E and
Test1 files are pinned. Fresh aggregate and receipt; no automatic network.
