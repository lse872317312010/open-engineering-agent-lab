# Tadese et al. Indy7 temperature-dependent friction and published tables

DOI [10.3390/s22249708](https://doi.org/10.3390/s22249708), Sensors 2022,
22, 9708. Exact CC BY [publisher PDF](https://mdpi-res.com/d_attachment/sensors/sensors-22-09708/article_deploy/sensors-22-09708.pdf)
21 pages (2,136,116 bytes), SHA256
`5ef1c473926367a753b0c381c8a22fb392dc570d21c8675c17b68e742c23468b`.
Tables A2 (pp.19–20), 3/4 (p.16) and 2 (p.9) extracted locally with Poppler
`pdftotext -layout` on verified source bytes. No source paper or raw table
redistributed. Data availability statement is not applicable, original
measurement logs absent. Original values of the temperature-dependent
viscous coefficient functions are not fully specified by Table2.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_indy7_friction_audit \
  --source-pdf "$PDF" --out /tmp/indy7-review.json
PYTHONPATH=src:. python -m benchmarks.frontier_indy7_friction_audit \
  --source-pdf "$PDF" --out /tmp/indy7-review.json --verify-only
OEAL_INDY7_PDF="$PDF" PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_frontier_indy7_friction_audit.py
```

## Published-table arithmetic audit, not model re-identification

Use the source Appendix A2 formula 100(cold−hot)/cold, display absolute
percentage and separately test the numeric direction arrow. Nearest
decimal rounding intervals on cold/hot and reported percentage are
checked conservatively; this assumption does not exclude truncation.
Five symbolic pairs of equal displayed 1e−6 values are separate
display-only observations rather than inferred exact physical invariance.

On 58 pairs per method, central and nearest-rounding definite magnitude
above 20%: 39 conventional vs 1 proposed. Printed percentages indicate
38 vs 0. Four percentage entries are outside nearest-rounding intervals:
conventional B1 (5.3 vs 5.382%, which could be truncation),
B4 (18.04 vs 1804.41%), B27 (160.03 vs 39.869%),
proposed B18 (0.81 vs 34.130%, with direction disagreement).
Proposed B37 also has a direction disagreement. Preserve source values
and uncertainty; not a judgment of the complete paper or author code.
The proposed method still has a much smaller count and median relative
change based on displayed numbers, but not zero changes above 20%.
The 36 Table3/4 reported RMSE comparisons (6 joints, 3 trajectories,
2 temperatures) all improve, and all printed improvements are compatible
with rounded displayed RMSE. Source reported maxima 78.37% cold and
61.64% hot. These are source aggregate outcomes, not reproduced raw
torque measurements. 152 native ratio evaluations checked against Decimal.

## Conditional bristle component and direction counterexamples

Eq12–16: use exact Table2 sigma0/sigma1 for six joints, 0.25 ms sample
interval from paper. The source friction magnitude g is not supplied per
test; explicitly synthetic constant g=1,5,10 N·m, speed ±0.2,±1,±2 rad/s.
108 scenarios, 50 holds each, native bristle exact step arithmetic with
external exponential compared to direct elapsed-time expm1 reference.
5,400 holds state max 2.17e−17 rad and bristle torque 1.07e−13 N·m.
Eight conditional explicit-Euler cases with pole magnitude above one
(max 7.402), not a claim authors used Euler or had instability.
Eq14 as printed uses only absolute velocity, giving an even nonnegative
viscous magnitude. Eq16 adds it without explicit direction. Use synthetic
viscous magnitude 2g, source bristle steady state and both velocity signs:
54 of 108 literal cases yield negative predicted dissipated power, whereas
a sign-consistent odd extension yields none. Eq19 is a magnitude fit;
these are alternate interpretations, not proof of the authors' actual
implementation or actual hardware torque. No complete temperature model,
robot inertia re-identification, original controller or hardware acceptance.
