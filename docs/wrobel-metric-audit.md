# Wróbel fixed24 metric audit: original simulation aggregates and objective

DOI [10.3390/en18236113](https://doi.org/10.3390/en18236113), exact CC BY
publisher PDF, 13 pages, SHA256
8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997.
This is a different gate from the existing Fig7 native controller experiment;
no new paper identity or Fig4/5 author simulation replay. Source pp.6,8,9
visually verified, Eq24/26 really contain absolute bars despite PDF text
extraction omitting the bars in Eq24. Tables1/2 extracted from exact verified
PDF bytes; no paper PDF or raw traces distributed.

Table1 (three simulations, four tracking/effort variables): Eq25 divides each
method's MAE by ideal system MAE. Under nearest-last-displayed-digit intervals,
all 24 reported ratios are compatible. Comparing two-layer MAE against
single observer MAE instead, two-layer is strictly better in 8/12 and
strictly worse in 4/12 under these rounding assumptions. Test1/2 each has
two worse (motor speed, electromagnetic torque), Test3 all four better.
The "ideal" denominator is a different comparison, not improvement percentage.
Table2 estimates errors for Test1 only; 4/4 two-layer displayed estimates
improve, reductions 29.14%,52.53%,47.98%,56.76%. Eq27's load-speed printed
212.1% ratio differs from center 210.6383%, attainable nearest-round interval
209.35175–211.92758%; even printed ratio width ±0.05 pp does not overlap.
Other 3 compatible. This does not rule out truncation, unpublished precision,
or other data conditioning; no inference about author intent. Total28 OEAL
native arithmetic ratios independently evaluated via Decimal, max
2.85e-14 percentage points.

Separate synthetic counterexamples, not claimed feasible source trajectories:
- Eq23a multiplies two absolute speed-error sums: (0,30) and (30,0)
  score zero versus (1,1) score one absent penalty. The objective alone need
  not penalize every individual error.
- Eq23b printed positive shaft upper bound penalty at -3 p.u., bound 1.5,
  gain1 is zero; hypothetical symmetric comparison 1.5. Hard bipolar MPC
  constraints are separate, and actual author violation is not inferred.
- Eq22 denominator upper index n may mean number of observers (3) or current
  weight index. For raw [1,2,3], all-three normalization sums1, literal prefix
  13/6, inconsistent with Eq21. Prefer the source prose meaning, retain
  indexing ambiguity. Sum1 alone with arbitrary time-varying signed weights
  does not prove stability: conditional individual error .75^k, signed weights
  [2^k,1−2^k,0] sum1, combined1.5^k. Positive weights instead bound the convex
  combination by maximum individual magnitude. No claim that source Eq20
  or its omitted regularization implements these signed weights.

```bash
PYTHONPATH=src:. python -m benchmarks.wrobel_metric_audit \
  --pdf "$PDF" --out "$RESULT"
PYTHONPATH=src:. python -m benchmarks.wrobel_metric_audit \
  --pdf "$PDF" --out "$RESULT" --verify-only
```
Requires pdftotext only for exact source table replay, no SciPy. No actual
author raw measurement rows or full paper/hardware acceptance.
