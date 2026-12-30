# Wang et al. 2026 IASMO/FPS-PLL: source-bound finite search audit

Xiang Wang, Xu Sun, Liming Deng, Luying Feng, Zhe Yang, Keren Xie and Heng Jin,
"Sensorless Strategy for Controlling SPMSM Combining Improved Adaptive SMO and
Finite-Position-Set PLL", Actuators 15(3), 134, 27 February 2026.
DOI [10.3390/act15030134](https://doi.org/10.3390/act15030134).
Exact 17-page original publisher CC BY 4.0 PDF,
2,430,142 bytes SHA-256
`736c153e733cd3aabc18a2a4c90ea56bda00f38cc88a62ea2855152f73d929bb`.
Use operator-local PDF, no source bytes, plots or measurements packaged.
Canonical public source:
https://mdpi-res.com/d_attachment/actuators/actuators-15-00134/article_deploy/actuators-15-00134.pdf

## Actual source and source-scoped comparison

Table 1 is extracted from exact page 15 using Poppler, not mock author data.
SMO / 64-position / proposed 20-position execution times 6.12 / 101.61 /
61.26 microseconds. At the **author's 4 kHz (250 us)** these consume 2.448% /
40.644% / 24.504% of a period. A hypothetical unchanged runtime at 10 kHz would
consume 6.12% / 101.61% / 61.26%; not a measured 10 kHz result, not a WCET
or complete control-loop budget. 68.75% lower search count versus 39.71% lower
reported execution time. The reported standard deviation and variance of
position error agree at printed precision (three methods). Source acceleration
page 12 prints 0.074 rad for the 64-position peak and 0.075 rad for 20 positions:
the latter is slightly larger, notwithstanding prose about reduction.
Reported source experimental results are retained as author aggregates only.

## Independent numerical tests

Source Eq. 16 cost is negative projected q-axis back-EMF.
Generated OEAL arithmetic uses explicit trig inputs; sector/search control is
ordinary Python, not a generated full observer. A complex projection provides
independent code reference; known exact electrical angle provides independent
phase reference. Eq. 17/18 with Fig. 7 use a fixed base pi/8: 10 levels, 2
evaluations each, carried best objective. Fig. 5 separately shows overwriting
the previous step; literally re-halving that mutated base leads to far smaller
search movement, not the claimed constant-base resolution. Both are retained
without guessing author firmware. 1,028 angles (including exact axes), 41,120
cost evaluations; fixed base max 0.000766991 rad, none above printed resolution
(with tolerance). The literal mutating-base branch max 0.140731 rad, all
1,028 above resolution. The source positive-rotation quadrant map is ambiguous
without speed sign at negative rotation; zero EMF is rejected. 1mV perturbation
with 1mV vs 1V EMF is a conditioning witness, not measured noise. Wrap derivative
uses minimal circular difference, which still needs a bounded speed assumption.

Eq. 13/14 stability proof premises are not implied by the printed coefficient
signs alone. When instantaneous error and its integral surface have opposite
signs, the first derivative term can be positive even with chi=R/(2L).
K integrates its own history and can oppose the present surface.
A small surface and nonzero EMF also permit positive instantaneous V derivative
under explicitly assumed unit-level coefficients. These rational/finite
counterexamples test the sufficiency of premises, **not source hardware
instability** or a claim that the actual tuning is wrong.

The native OEAL average dq PMSM uses exact source R=.27 ohm, Ld=Lq=.68 mH,
flux=.012475 Wb, 250 us. Source pole pairs/inertia/observer gains and filter
not specified, so branches assume 2/4 pole pairs, 0.001 kg m^2 placeholder
with torque-matched load, Iq=2A, constant equilibrium at source speeds
1200/1400/1600 rpm plus a reverse 1200 rpm witness. Eight native traces of
80 periods (640 holds). dq state derivative and stationary voltage balance
are compared against analytic signed rotating back-EMF; maximum error less
than 3e-15 V. Native angle extraction uses exact state derivative, **not**
a sampled current estimator. Same-epoch aligned errors stay within
pi/4096; one previous-epoch EMF gives 0.0636--0.16793 rad maximum error
depending on speed/pole-pair assumptions. Uncorrected negative speed leads
to ~pi error. No original current-loop gains, observer reaching-law gains,
SMO filter/PLL, ADC/PWM timing, DC link, startup/acceleration/load waveforms,
or real measured sample rows are inferred. No author closed-loop replay,
scientific acceptance or hardware acceptance.

## Reproduction

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_wang_fps \
  --pdf /authorized/article.pdf --output /local/result.json
OEAL_WANG_FPS_PDF=/authorized/article.pdf PYTHONPATH=src:. \
  python -m unittest tests.test_frontier_wang_fps
```

Tests without operator-local PDF skip only original table extraction; native
requires NumPy, with explicit dependency skip when absent. Poppler is needed
for actual source extraction. The strict local PDF hash is checked before
external source extraction. CLI outputs derived aggregates, not source text.
