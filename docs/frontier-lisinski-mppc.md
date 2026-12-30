# Lisiński and Tarczewski fast-gradient causal horizon audit

Exact CC BY 4.0 VOR: H. Lisiński and T. Tarczewski, *Performance Analysis of
PMSM Servo-drive with Model Predictive Control Schemes for Moment of Inertia
Variations*, Power Electronics and Drives 11(46), 476–492 (2026),
[DOI](https://doi.org/10.2478/pead-2026-0032). The direct publisher PDF is
14,562,312 bytes, SHA-256
`fa09f6e63b82cd59c5b09880145f0c473f99b3f9e667d9557cd9636279e3d4af`.
No paper or raw measurements redistributed.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_lisinski_mppc /absolute/article.pdf
OEAL_LISINSKI_PDF=/absolute/article.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_frontier_lisinski_mppc.py
```

## Timing, normalization and source-based numerical probes

Eq. 3 is a simultaneous forward Euler update; Table 4 has 10 kHz sampling,
1.05 Ω, 12.7 mH, PM flux 0.2544 Wb, 3 pole pairs, viscous coefficient 0.014,
three inertias 0.0072/0.0177/0.0313 kg m² and VSI gain 100. The source Table 4
rounds torque constant to 1.14 versus Eq. 2's 1.1448 from flux; the compiler
and strict Euler use Table 4, the native PMSM uses physical flux-derived
torque. Physical volts are explicit, not normalized command.

With an issued old hold k→k+1 and candidate new hold k+1→k+2, strict Eq. 3's
new voltage affects k+2 current, but not k+2 velocity or position. The
printed full fast gradient Eq. 19–20 contains nonzero velocity and position
sensitivities; it is exactly reproduced by a same-step sequential
current→velocity→position update using physical volts. This is a distinct
causal interpretation, not asserted to be author firmware. The ideal hybrid
current-reference-as-input Eq. 21 likewise matches sequential position
update, not simultaneous mechanical Euler. A 100× chain multiplier applies
to state sensitivities if using normalized u, while cost penalty must follow
its defined port. No claim about which normalization author implemented.

27 probes give exact OEAL compiler versus independent simultaneous Euler,
strict Jacobian FD error below 4e-15, sequential Jacobian below 6e-14 and
sequential cost gradient below 7e-7. Literal printed Jacobian with
normalized input misses by 0.779528; correctly chained FD agrees to 6e-12.
At Table 3 weights and physical volts the sequential Hessian largest
eigenvalue equals Eq. 24's q derivative (1.14846–1.15156). Under strict
simultaneous Euler and physical native hold, substituting the printed
mechanical Jacobian changes numeric weighted cost gradients by up to
258.635 and 216.470 respectively in these selected probes. These are scaled
cost-gradient units, not tracking errors. Native RK4 dq voltage hold
8 vs 16 substep finite-difference Jacobian differences below 4e-13; actual
mechanical voltage-sensitivity ratios to printed values about 0.5007 for
speed and 0.1670 for position. Current/position reference timing and exact
author accelerated optimization code remain unknown.

## PVVS candidate epoch and sign

The source text defines candidate error from k+1 predictions, but printed
Eq. 9–10 use k+2. Evaluating k+2 using prior held voltage is one explicit
non-circular interpretation, not a recovered author convention. Eq. 11
printed polynomial gives +0.2 A → 0.380928 V, +0.78 A → 97.497373 V, whereas
−0.2 A → 0.568288 V, −0.78 A → 108.611381 V. Table 4 ideal max voltage step
100*Ts/L=0.787402 A gives 101.296095 V. Published approximate anchor values
and signed/absolute error alternatives are retained. Frozen k-speed in Eq. 4–5 is retained during the second current prediction. Four candidate
quadrants and radial clipping at 100 V are used.

Three epochs/sign modes × three inertias × two bounded current-reference
magnitudes × 400 periods = 7200 native OEAL PMSM RK4 holds (4 substeps).
These are independent current-only ±1/±4 A step conditions; not the
source position chirp, no outer PI, FGM, load observer, PWM switches or
hardware resonance model. One-sample old-voltage actuation delay is
explicit. At Jmin and ±1 A, predicted-k1 signed gives 0.235367 A q RMSE
with 3 saturated voltage commands; predicted-k2-old signed gives 0.349089 A
with 159; absolute-k1 gives 0.236465 A with 3. Other branches can improve
or worsen, so not evidence for selecting the original firmware variant.
No requested voltage exceeds the radial constraint except floating-point
rounding; no hardware claim.

Original Table 5 experimental summaries are transcribed into separate
source_table5 fields. Hybrid CCS iq ripple 0.4387 A vs full CCS 0.6489 A;
the four full/hybrid FGM/CCS position ISE and ripple values are original
paper data, not compared to the independent current-step RMS. The original
2–10 Hz position sweep, residence/observer/Nesterov initialization details
and raw measurements are not recovered. Scope acceptance remains false.
