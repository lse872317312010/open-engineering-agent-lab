# Lu/Kang/Shen 2026 composite regulator: source and conditional native checks

Qing Lu, Xiang Kang and Xinxiang Shen, "Deadbeat predictive current control
strategy for permanent magnet synchronous motor based on composite control
strategy", IEICE Electronics Express 23(13), 20260124, final July 10, 2026.
DOI [10.1587/elex.23.20260124](https://doi.org/10.1587/elex.23.20260124).
Public final J-STAGE six-page PDF, 974,061 bytes SHA-256
`f2b8ce09094c5f723f27f030af0c07c84e6c5ee876ffaf722c3a71a78b864de9`,
CC BY-NC-ND 4.0. Original source local only:
https://www.jstage.jst.go.jp/article/elex/23/13/23_23.20260124/_pdf/-char/en .
No original or derivative image, PDF, waveform, article text or author code
distributed. Independent code implements functional mathematics, not source
content copying; output contains only numerical facts and conditional tests.

## Source facts and display

Image-only Table I manually reviewed from exact page 4 render (180 DPI
Poppler PPM SHA f7c2e658c04aa852db635ebe06df3356c735e7883a6f70256b5c99839ae298a8):
rated voltage380 V (not DC bus), R2.857 Ω, L8.5 mH, p4, flux .175 Wb,
2500 rpm, rated torque15 N m. Page4 prose source experimental speed sequence
200/400/600 rpm, conventional fluctuation -16 to +16 rpm vs composite
-10 to +8 rpm, approximate settling .6/.3 s, q fluctuation .7/.4 A, load
step0→6 N m. Numerical source facts only; source measured waveform samples,
settling criterion, gain/normalization, sample period, actual bus voltage,
inertia/damping and speed-loop structure timing unbound. Do not claim
source speed-loop or experimental reproduction.

Fig.3 exact original page3 180 DPI Poppler PPM SHA
ad234dbb5242d24a606e854ab99bce5a7effffdf59675a0b80728d53674987c3.
Local pixel inspection at four unambiguous columns, three color strokes
(K2 red, K1.4 blue, K.8 green). Log frequency calibration x911..1291
for 10..10,000 rad/s with ±1 px bounds; y504=0dB,y665=-30dB with axis
and stroke tolerance. Only derived frequency/dB intervals are recorded,
not cropped or derivative images. Eq11 BPF discretized by bilinear map:
assuming ω=2π50 rad/s and Ts=100µs (not author values), 5/12 source
display intervals overlap conditional model. A stronger same-parameter
test avoids those assumptions: at a shared frequency, Eq11 magnitude
satisfies |H|²=1/(1+(X/k)²), where X depends on ω and Ts but not k.
Infer X from each color's observed dB band. All four columns have
disjoint three-way intervals within selected visible uncertainty.
This flags incompatibility with a **shared** ω/Ts Eq11 magnitude model
under this axis/curve reading, not that a different plotting procedure,
normalization, independent parameter choices or author's firmware
is necessarily wrong. No source image derivative provided.

## Conditional mathematics and native current loop

Eq11 is a band-pass. Digital coefficient recurrence generated via
existing OEAL scalar model, independent frequency-domain bilinear
calculation; k=.5/.8/1.4/1.414/2, assumed100µs and 50Hz center.
All poles inside unit disc, exact DC gain0, peak amplitude1 at
314.133 rad/s after bilinear frequency mapping. Independent transfer
reference max2.585e-13. Standalone unit-step BPF transient peak
.3557→.7357 across k range; returns to zero. Do not interpret standalone
response as source full closed-loop overshoot. Fig4 shows subtraction
of D2 branch whereas text describes parallel connection; with either
sign the DC gain of this branch is zero. A finite P branch cannot alone
guarantee zero steady-state error under constant nonzero load, absent
other compensation. No source speed-loop gains inferred or actual
stability claim.

Eq5/10 use electrical-speed dq volts and one-step Euler inverse; Eq1
instead multiplies already named electrical speed by pole-pairs,
and Eq4 printed q derivative lacks q-voltage term. Preserve alternatives,
not infer author firmware error. Native source electrical parameters
tested at 200/400/600 rpm, assumed sample50/100/200µs, initial id0/iq2A,
one-step target id.1/iq2.25A. Actual rated380V not treated as DC link;
conditional 200V command cap only. 18 proposed cases, nine Eq10
electrical speed accepted; seven literal double-p accepted and two
rejected before integration. 16 holds, 128 RK4 substeps via existing
native dq derivative with fixed mechanical speed, inertia placeholder
.01 kg m². Independent exact complex dq hold used for comparison;
max difference 3.196e-10 A. Correct Euler targets exact, native errors
up to .011051 A; literal double-p native max3.00551 A and higher
voltage cap rejections. Missing q input and one previous equilibrium
held command are separate conditional negatives; latter has .269258 A
target deviation if command has not changed yet. Source unknown
current-loop sampling/voltage limits prevent admission of an exact
original controller. No source hardware/complete scientific acceptance.

## CLI

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_lu_composite \
  --pdf /authorized/article.pdf --output /local/result.json
OEAL_LU_COMPOSITE_PDF=/authorized/article.pdf PYTHONPATH=src:. \
  python -m unittest tests.test_frontier_lu_composite
```

Exact source PDF checked before Poppler extraction and local PPM render;
PPM pixel masks use standard Python, no optional Pillow. Two actual
source tests explicitly skipped without local PDF. NumPy required for
native PMSM, explicitly skipped if unavailable.

Publication requires a fresh normalized output path in an existing unlinked
directory; existing regular files, hardlinks, symlinks (including dangling),
and linked ancestors are rejected. Same-directory exclusive staging, file
sync and atomic no-replace link prevent replacement and partial final
results from ordinary write/race failures. A changed parent observed during
calculation is refused. This is ordinary local-process integrity, not an
adversarial-host or power-loss durability attestation. The reviewed compiler,
paper-source and native PMSM file identities and imported locations are
checked before numerical execution and recorded in the result.
