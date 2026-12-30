# Chen IDV-IMPVC conventional Table 3 baseline identity

Existing DOI 10.3390/act15090495, Chen et al. Actuators 15(9), 495
(2026). Exact local publisher VOR CC BY4, 23 pages, 9,401,737 bytes SHA-256
`db0205c622f38e200e6bc45a1e5f9240a4309661074d3b4bbef22f117bd0f3c9`.
Distinct from prior `frontier_chen_idv` and `chen_idv_affrls_loop`;
preserve their dual-vector/affrls evidence. This study isolates source §5.1
comparison of conventional single-vector MPCC and MPVC. It is not the
author's full speed/current-loop model or physical hardware experiment.

```sh
PYTHONPATH=src:. python -m benchmarks.chen_table3_cost_identity --pdf /absolute/local/article.pdf --out /absolute/local/new.json
PYTHONPATH=src:. python -m benchmarks.chen_table3_cost_identity --pdf /absolute/local/article.pdf --verify-only /absolute/local/new.json
```

Table2: 24 Vdc, five pole pairs, R=.17 Ω, Ld=Lq=.27 mH, ψ=.00735 Wb,
J=.000029 kg·m², Ts=66.67µs; §5.1 1500rpm and .5Nm load. Actual
electrical frequency 125Hz. Freeze mechanical speed rather than invent
missing speed-loop gains and current-reference trajectory. Use
id-ref=0; q-ref=.5/(1.5×5×.00735)=9.07029478458 A based on Eq2,
electromagnetic torque equal to the stated load in this conditional
fixture only. Initialize current at that reference and choose angle 0.
The single held stationary vector applies immediately for one printed Ts.
No real PWM/ADC or author initialization inferred.

Under the same Eq1/3 isotropic Euler predictor, same state, target, angle
and clock, the Eq4 voltage reference is the inverse current prediction:
i_ref−i_next=(Ts/L)(v_ref−v_candidate). Consequently the unweighted
squared current cost multiplied by (L/Ts)² equals Eq5 voltage cost.
Use all eight source vectors (two co-equal zero states), not the
proposed expanded virtual vectors. Compare all eight scalar costs,
all 28 label-pair rankings and minimum tie sets; use inclusive relative
1e−12 numerical tie band and deterministic lowest label in each common
set. The independent direct current predictor is not the inverse Eq4
implementation; Eq4/5 use existing OEAL source-bound compiler and the
existing stationary MPVC selector checked against the co-equal set.
Separate native PMSM states each use existing held stationary-vector
RK4/native port and independent exact complex RL rotating-EMF endpoint
oracle. No new plant. The two explicit artificial tie cases at zero
and midpoint zero/active preserve duplicate labels, not an author
switching-transition policy.

Four one-factor/policy counterexamples on the same native states:
only MPCC uses next electrical angle, one queued prior voltage then
next-angle candidate, or fourfold d-current cost; separate anisotropic
Ld=L, Lq=2L fixture uses matching inverse/predictor but ordinary
isotropic current cost scale. All compare actual candidate minimum sets
and strict pairwise rank inversions. These are declared negatives, not
guesses for the actual source MPCC.

Read source Table3 printed decimal strings with half-last-digit
intervals (respect the one-digit .9 and .1). Torque and d-ripple
interval overlap across source methods; q-ripple (.745–.755 vs .85–.95A)
and THD (7.075–7.085 vs 7.175–7.185%) disjoint. Both source torque
intervals are consistent with q ripple × KT=.055125 Nm/A under the
same metric convention. The source results differ, but source MPCC
weights, prediction horizon/delay/time/angle/tie policy, reference
trajectory, exact ripple/THD definition and metric window are not fully
specified. The equality theorem does not imply an author error.

Metric window prespecified [0.04,0.104)s = eight 125Hz electrical cycles.
Printed 66.67µs clock yields 960 endpoint samples .040002 to .10393853s.
Phase-A current is real stationary current after inverse Park under
amplitude-invariant convention. Fit joint DC and sin/cos at exactly
125Hz and integer harmonics through order40 (5000Hz below Nyquist),
not FFT nearest bin. Deterministic Gram/Cholesky fit with independent
modified Gram-Schmidt QR coefficient comparison. THD = 100 × sqrt(sum
harmonic amplitude² orders2–40) / fundamental amplitude. Nonharmonic
residual separate. Sampled endpoint peak-to-peak torque, q/d current
and half-span sensitivity retained; not measured ripple or source FFT
definition. No tuning on original printed comparisons.

Actual paired conditional native outcomes match each other exactly,
not the original paper: all eight Table3 metric cells miss, including
half-span sensitivity (except THD where not applicable). Nominal
q/torque p-p 4.024669A/.221860Nm, d p-p4.092351A, THD11.393864%.
Do not claim full scientific, experimental or hardware admission.
Request precise original baseline MPCC policy/clock and commanded current
trace, source ripple/THD window/harmonics and raw time record before
original numerical acceptance; missing speed-loop gains cannot be
fabricated. No original figures, traces or source paths exported.
