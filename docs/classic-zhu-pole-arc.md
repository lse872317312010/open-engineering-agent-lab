# Zhu/Howe 2000 source Fig9(c) pole arc diagnostic

Exact authorized PDF SHA 0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db.
This is distinct from prior Fig10/11 skew audit. The original Eq4 gives α=(N−k1)/N,
N=lcm(slots,poles)/poles. Eq5 adds empirical fringe shift k2, usually .01–.03. TableIII
9/8 has 8 interior optima, 6/4 and 12/4 have 2 each. Original Fig9(c) labeled
α=.913 near-zero for 9/8 gives k2=.02411 relative to 8/9. The source plots are original
analytical 2D display results (fringe included), not raw FEA or hardware.
Read first-quarter of the seven labeled traces from original page410; 180dpi, 1530×1980,
columns980–1005 near 1.25°, bands anchored by visual trace association. Dashes leave missing
columns. Torque baseline y1451, scale287.5px/Nm; median ink and ±.025Nm approximate
display box, not measurement uncertainty. The source sign-reversal anchors are preserved.

Candidate: normalized ideal rectangular window Fourier coefficient −sin(πN(α−shift)).
This heuristic effective-arc shift uses the source near-zero label and is not the author's
fringing field solution. Fit only .86 quarter-torque to scale; other labels held out
except .913 which is the crossing anchor. Separately fit the no-fringe comparator at .86.
Evaluate one finite harmonic with existing OEAL compiled Eq1 model (scale t1 via input,
zero other harmonics, no skew), 201 angles over one 5° period per α. Compare quarter value to
display interval; independent analytical quadrature of the rectangular window verifies
the candidate coefficient, not electromagnetic field correctness.
Shifted candidate 3/5 held arc quarter points overlap; .97 and full arc fail. No-fringe
0/6 held overlaps; .89 wrong sign and full arc erroneously zero. This confirms
sign/optimum usefulness only and exposes amplitude-model limits; does not claim source error,
full analytical/FEM reproduction, motor performance or hardware acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_zhu_pole_arc \
 --source-pdf "$OEAL_ZHU_PDF" --out zhu-pole-arc.json
```
