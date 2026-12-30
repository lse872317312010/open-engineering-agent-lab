# Zezula six-turn effective issued-voltage residual transfer

Existing DOI 10.1109/TIE.2026.3755345, author arXiv v1 and paired
CC BY4 Zenodo 10.5281/zenodo.21717722 data. Exact local PDF, MAT and MLX
are pinned by the existing reviewed decoder; no author code is executed
and no raw data is distributed. The 100 µs fault-current and issued dq
voltage records are numerical inputs, not independent measured terminal
voltage or Rsc. No thermal or hardware identification is claimed.

The source describes four sequential 2 s Rsc levels. Use the logged
detected fault time (not independently measured switching epochs) as
origin. Fit only the unmitigated worst nominal plateau, [6.25,6.85) s;
hold out [7.05,7.65) s from each run, and preserve [0.3,1.7),
[2.3,3.7), [4.3,5.7) as cross-regime counterexamples. Both candidate
lag taps and next target remain inside their own window. Full-record
sin/cos contains zero-norm points; only post-detection data is admitted
(phase sign checked against recorded speed).

Fit effective f[k+1] = a f[k] + b v[k-lag] + c, v the phase-a
projection of recorded issued dq at its recorded angle. Fixed lag choices
0/1, affine and no-intercept comparisons; select affine delay using
training RMS alone. Column-scaled SVD and independent QR with rank/
conditioning gate. Coefficients are frozen, no held-out adjustments.
Compare all four Table I Rsc-derived Eq2 coefficient pairs at both lag
choices, and persistence, on each window. Forced replay supplies recorded
future issued commands and seeds only the first measured state; it is
not a closed-loop forecast. Common compiler checks the separate derived
effective mapping only, not source physical Eq2.

Run using the previously reviewed mat-io 1.0.1 decoder on PYTHONPATH:

```sh
PYTHONPATH=src:.:/authorized/decoder/site OPENBLAS_NUM_THREADS=1 \
 python -m benchmarks.zezula_effective_residual \
 --source-root /authorized/exact-source --out /private/new.json
```

Actual rank 3, scaled condition about 3.52; lag1 train RMS about
0.35152 A vs lag0 0.35236 A (<0.24% difference). On nominal worst
plateau held-out fault-only/compensated, frozen one-step RMS about
0.35475/0.36123 A. The compensated holdout slightly favors lag0 instead.
Earlier levels fail transfer (e.g. first plateau fault-only 3.85589 A
versus persistence 0.43933 A); do not infer physical resistance or
voltage delay. Actual raw source, parameters, hardware, full controller,
and independent experimental validation remain separate gates.
