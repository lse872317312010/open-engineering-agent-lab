# Briz complex vector PI source confirmation

Exact authorized paper DOI 10.1109/28.845057, SHA-256
4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10,
9 pages; printed p821 Fig9/Eq9 visually audited. Table I R=1.1Ω, L=3.7mH,
200 Hz continuous bandwidth. Source complex convention converted to d+jq.
Existing 100 us generated old-state/Euler PI component is a discrete
projection, not the author's digital implementation clock.

```bash
PYTHONPATH=src:. python -m benchmarks.confirm_briz \
 --source-pdf /private/Briz.pdf --source-archive /private/prior-native.zip \
 --output /private/fresh
```

Fixed generated model; independent rational bilinear coefficients and complex
reference, 40 arbitrary cases and 240 synthetic zero-start sequence ticks.
Continuous zero matches pole, while Euler integrator zero differs from exact
sampled RL pole (at 200 electrical Hz, ~.008252 in z plane); signed
cross-coupling and wrong new-state voltage alternatives are retained.

The exact prior source-conditioned native archive has a separate Fig12b
100 us dq-hold no-delay trace of 1,001 samples / 1,000 active intervals,
with nonzero pre-equilibrated integral. It is not silently replayed as a
zero-start generated sequence. Existing compiled model executes on each
recorded old state; voltage and integral transitions are checked, and the
independent exact complex RL held solution verifies archived plant intervals.
No archived author/replay code is executed. Terminal sample has no following
physical interval. The original figure comparison still fails: model phase
dip 10.9986A versus approximately 9.7391A source raster (±.3478A), and the
amplitude peak is likewise outside the selected pixel band. These are not
raw author measurements or a conclusion that the paper is wrong.

EvidenceLib contains exact source/archive model receipts and numerical
derived witness CSVs, no source PDF or raw archive redistribution. No claim
of physical sampled clock, delay, saturation or original hardware/whole-study
acceptance. Set OEAL_BRIZ_ARCHIVE to the private exact reviewed archive for
the actual archive fixture test; missing fixture skips it explicitly.
