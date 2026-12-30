# Ortatepe/Özlü sequential RLS: source-conditioned rank, epoch and estimator checks

Zafer Ortatepe and Eren Özlü, "A Computationally Efficient Sequential RLS
Estimator for PMSM Parameters: Algorithm Design and Experimental Verification",
Gazi University Journal of Science, Part A, 13(1), 419–433, 31 March 2026.
DOI [10.54287/gujsa.1891854](https://doi.org/10.54287/gujsa.1891854).
Exact publisher 15-page PDF, CC BY-SA 4.0, 1,423,002 bytes, SHA
`e338e383ab02d7a530d97a627b9429b270d0fd7cafcec9a7248fe6627aa42ab6`.
Public source https://dergipark.org.tr/en/download/article-file/5730691 .
No source PDF, images, original software, or experimental data distributed.
The code is independently implemented; numerical facts and scoped
source-equation interpretations are attributed.

## Exact source gates

Table 2: 500 W, 48 V bus, 15 pole pairs, LCR R=.154 Ω,
Ld=Lq=270 µH and flux=.021 Wb. Table 5 startup d [0.2,.0005], q
[.0005,.01], covariance .001I for each block, λ=.995, α=.9 and 20 kHz
sampling. The body gives .95 as an illustrative filter coefficient;
the benchmark uses actual Table 5 .9. λ effective memory ~200 samples/10 ms.
Table 3 reports standard 25.2 µs/50.4%, sequential 14.4 µs/28.8%,
a 42.86% reduction at 20 kHz. Abstract and conclusion separately
report sequential 26.5 µs, abstract 53%; these are not the Table 3
timing and must not be treated as one measurement or WCET.
Table 4 author reference/estimated resistance .154/.158 Ω, Ld270/258
µH, Lq270/260 µH, flux .021/.0215 Wb. Recomputed relative errors from
rounded printed values 2.5974%, 4.4444%, 3.7037%, 2.3810% vs source
2.59%,4.44%,3.70%,2.38%; no unrounded raw values available.
Six-hour thermal experiment is prose/figure context only; no local
source logs or thermal experiment reproduced (Fig.8 caption also
does not match its resistance narrative).

Eq7 d-axis sequential pseudo-target uses previous q inductance.
Eq8 uses current-step d block estimates, but printed q-regressor
contains d-current derivative instead of q-current derivative.
The direct Eq1 voltage equation gives q derivative. At d derivative
zero and q derivative1000 A/s, nominal L yields .27 V difference.
Both source interpretations retained. No inference as to what authors
actually coded. Standard scalar-observation RLS can also use a scalar
innovation denominator with a 4x4 covariance; the source measured
speedup doesn't prove that all joint RLS necessarily require a dense
4x4 matrix inversion on every update.

Exact ideal id=0 and did=0 yields rank0 for d block even when dynamic
q regression rank2. Covariance with no excitation grows from .001
to 22.586 after 2,000 updates at λ=.995. This witnesses information
loss without claiming author covariance behavior. Nominal no-load
voltage magnitudes calculated under phase-peak amplitude convention:
6.597/16.493/26.389/32.987 V at 200/500/800/1000 rpm. Assumed linear
SVPWM limit =48/sqrt(3)=27.713 V; 1000 rpm out of domain under this
assumption. Source modulation/field weakening or flux scaling may
differ, so this is conditional, not a claim the experiment is impossible.

## Native OEAL scoped experiment

Synthetic inverse-Euler voltage command produces actual held native
electrical-current trajectories at fixed 200/500 rpm, d targets
0/.03/.5 A sinusoidal at 23 Hz, q target 2 A plus .6 A at 37 Hz.
Speed clamp, inertial placeholder .001 kg m², 4 native RK4 substeps
per hold with exact source electrical parameters. Commands capped
at 48/sqrt(3); 1000 rpm excluded before simulation under the explicit
assumption. Six traces ×2,000 holds =12,000 holds, 48,000 substeps.
No original FOC, load, periodic injection or raw measured data are simulated.

Three time/measurement hypotheses per trace:
- exact native state derivative and same-epoch voltage (oracle only);
- LPF on current/voltage at k, backward difference labels at k (source-like
  numerical interpretation, but author ADC/PWM epoch unbound);
- backward difference paired with previous actual held voltage and
  trapezoidal current on same interval, then one-pole filter all quantities
  together (separate hypothesis, not an author-algorithm correction).

For each, run Eq8 literal d derivative, Eq1-consistent q derivative,
and oracle-known nuisance parameters (true cross-axis terms explicitly
provided to isolate the two local RLS blocks, **not deployable as an
unknown-parameter estimator**). All 54 conditional estimator records
retained. Conditional engineering guard terminates at first attempted
nonpositive parameter or >100 times source nominal; no absurd parameter
is passed to a controller. This guard is not from source. Both source-init
literal and Eq1-consistent real sequential branches hit the guard in
all 36 tested conditional cases; do not generalize this to source hardware
or identify root cause as author tuning. Three of six same-label filtered
oracle nuisance cases also reject; other 15 known-nuisance runs finish.
Retain first rejected attempt and accepted/attempted count. Independent
batch information solve of actual sequential pseudo-targets checks the
recursive update across the attempted prefix; scaled discrepancy <1e-9.
Independent joint unweighted least squares on full data uses separate
4-column voltage regression, with physical parameter-scaled numerical
rank, not a second purported original controller. Exact same-epoch
oracle full joint rank4 yields all four parameters within 5e-13 relative.
Source-like same-label backward filtering severely distorts joint fit;
for 500 rpm d-amplitude .5 A, max error .8073 vs interval-aligned .0002089
relative. Oracle nuisance exact derivative final error .0005135.
Interval alignment improves these conditional fit metrics, but does not
make source-init sequential branches pass guard.

## Reproduction

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_ortatepe_srls \
  --pdf /authorized/article.pdf --output /local/result.json
OEAL_ORTATEPE_SRLS_PDF=/authorized/article.pdf PYTHONPATH=src:. \
  python -m unittest tests.test_frontier_ortatepe_srls
```

PDF exact identity required before Poppler extraction. No source test
fixture embedded. NumPy explicit optional test guard. No source scientific,
complete experiment or hardware acceptance.
