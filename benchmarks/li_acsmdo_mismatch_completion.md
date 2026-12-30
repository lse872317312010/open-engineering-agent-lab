# Li ACSMDO full-load mismatch completion (existing article)

DOI 10.3390/en19235672; publisher CC BY 4.0 VOR, 23 November 2026,
21 pages, 3,149,911 bytes, SHA256
0ee9c88bd9ef2b4b2662b7fd297698ebc4d03279e378cf4079e6873d7a8478f8.
The original file is operator-local; no image or waveform is bundled.
Existing exact full-load result and receipt are required as pinned in code.
The six earlier default-delay branches are reused without rerunning; the
separate previous 30 µs sensitivity branch stays in its previous evidence.

Run every missing index 0–20 exactly once with:
```sh
python -m benchmarks.li_acsmdo_mismatch_completion --pdf "$PDF" --prior "$PRIOR" \
  --case-index "$INDEX" --output "$CASE_DIR/case-XX.json"
python -m benchmarks.li_acsmdo_mismatch_completion --pdf "$PDF" --prior "$PRIOR" \
  --assemble "$CASE_DIR" --output "$FRESH_RESULT"
```
Index formatting XX is two digits. Use a fresh case directory, fresh output,
and retain the earlier sibling prior receipt. All results are aggregate-only.
The exact benchmark/core/source/prior pins are checked before execution.
Assembly requires all 21 identity-checked case receipts and optional PyMuPDF
for the exact source figure. Exceptions on a numerical path are retained as
rejected and no prefix metric is fabricated if the old runner raises.
These are conditional implementations of the source speed-loop gains and
1500 rpm, 5→15→10 Nm schedule, free-shaft native PMSM, 5 µs plant midpoint,
20 µs discrete control and distinct 10 µs record. The prior runner retains
its independent local fine integration, old-output PI ordering, first index
ties, conditional integration and ideal voltage decisions. Actual authors'
inverter latency, solver, release/tie conventions and acquisition data are
not given; this is not original firmware or physical verification.

Original Fig. 7 JPEG xref 7088 on printed page 16 is checked as exact source
bytes and exact RGB. Numeric bar-top intervals include ±3 pixel axis centres
and ±4 pixel bar-top uncertainty; these are display intervals, not source raw
measurements, confidence intervals or a proof of paper reproduction. All 16
Table 4 displayed RMSE/THD labels fall inside their corresponding intervals.
EV2_ISMO remains source-only; no substitute implementation or proxy metric.

Reviewed aggregate SHA256
ea7ee451f3bb14a0c1c5492a308b48588c8a175b001974f07b85d3f9a804dfa1.
All 21 new 60,000-tick cases complete: 1,260,000 control ticks and 5,040,000
midpoint plant advances. Together with six old cases, 27 distinct branches.
The source figure joint-RMSE display matches 27/27 conditional 10 µs record
values, 0/27 control-only 20 µs values; phase-A THD matches only 12/27 at
either epoch. Preserve those 15 THD disagreements, source definition and
record window uncertainty. The eight mismatch mean excludes nominal:
source conventional/CSMDO/ACSMDO 2.443/1.754/1.745 A versus native 10 µs
2.437481/1.751286/1.747228 A; native 20 µs 2.782971/2.084916/2.077498 A.
Source EV2_ISMO 4.264 A is not reproduced. The correspondence does not
remove adverse cases or establish authors' full original numerical or
independent hardware acceptance. No new paper identity is added.

Adverse ranking and tuning scope: excluding nominal, conditional 10 µs ACSMDO
outperforms conventional in all eight mismatch cases, but outperforms CSMDO
in only four of eight, versus the paper's five of eight statement. The exact
same 15 THD comparisons miss the source display interval at both epochs.
Source §5.1/5.2 reports a 158-candidate gain search for ACSMDO only; CSMDO
uses fixed gains. Small mean-RMSE differences are not evidence of a fair
causal comparison of reaching laws or an author error.
