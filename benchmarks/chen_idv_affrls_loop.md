# Chen IDV-IMPVC-AFFRLS: causal indexing and native conditional loop

Existing DOI [10.3390/act15090495](https://doi.org/10.3390/act15090495),
Wang Chen, Mengke Xiong, Xiaojie Zhou, Wen Sun, Actuators 15(9), 495 (2026).
Exact local publisher VOR 23 pp, CC BY 4.0, 9,401,737 bytes SHA-256
`db0205c622f38e200e6bc45a1e5f9240a4309661074d3b4bbef22f117bd0f3c9`.
Prior `frontier_chen_idv` geometry, source Tables3/4 and 144 one-period
native holds remain unchanged. This new additive benchmark evaluates
closed-loop incremental voltage prediction, dual-vector selection,
physical held segments and a bounded conditional AFFRLS interpretation.
Exact PDF and six existing core-file bytes checked before replay,
previous source parser verifies source tables. No author source data,
images or raw traces packaged.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.chen_idv_affrls_loop \
  --pdf /authorized/chen.pdf --output /local/fresh-result.json
```

## Source indexing and unresolved implementation

Table2 gives R=.17 Ω, Ld=Lq=.27 mH, ψ=.00735 Wb, 5 pole pairs,
24 Vdc, sample 66.67 µs. Source §5 1500rpm/0.5 N·m, model-only double
R/L and separate double-flux tests. Mechanical speed prescribed, id=0 and
ideal q reference from torque Eq2 (~9.0703 A), no speed/torque dynamics
or load control.

Let V_j be the voltage corresponding to interval j from i_j to i_{j+1}.
Under source Eq6's index definition u(k)=V_{k-1}, and y(k)=u(k)-u(k-1),
causal difference of two Euler recurrences uses R/cross Δi(k−1) and
second difference Δi(k)−Δi(k−1) (constant ω). Printed Eq21 instead
uses R/cross Δi(k); Eq24 uses Δi(k+1) and Δi(k), normally the next
voltage-delta row; paired with printed y(k) it uses a future current,
unavailable at that instant. This is a source-index ambiguity. Explicit
causal reindex, literal Eq21 hybrid, and stale y compared with the
newer available regressor are **separate** candidates. Stale y is the
late evaluation of a mismatched row pair, not execution of the literal
future row online. Unknown branch explicitly rejects future input.

Independent Euler-equivalent voltage from actual native endpoints and
true R/L/flux validates aligned equation algebra but is an **oracle**,
not a deployable voltage measurement. The physical start-angle mean
and integrated rotating dq mean of actual held subsegments are separate
voltage ports; no ADC/load timing or applied hardware voltage inferred.
All offline regressions preserve rank and residual, least-squares
estimate and conditioning. Rank two by itself is not source parameter
accuracy. Zero incremental excitation gives no estimate movement.

Native controller sets i(k+1) in Eq4/7 to current reference; source
initialization unknown, choose current initially at reference and first
incremental prior voltage from nominal equilibrium. Previous physical mean
in local start dq epoch enters Eq7 (or integrated dq mean alternative);
model-only double flux leaves incremental equations and initial
nominal prior unchanged, no physical flux change. Source Eq7 evaluation
via existing compiler and independent arithmetic, source Table1
sector-aware atan2 and Eq18 duty via old compiler and independent
cost ordering. Single-vector Eq4 comparator; same preferred pair true
Euclidean projection and reversed physical dwell order retained as
opposed interpretations. Source virtual vectors expanded into adjacent
half-duty physical held segments; no actual switching/ADC schedule.
Existing OEAL current derivative plus RK4 four substeps/segment,
independent exact stationary RL with rotating EMF. Numerical guard
50 A only, not hardware protection.

Source Eq26 block matrix update ambiguity resolved as standard 2×2
block RLS, independent information-form update before projection.
Eq30 source λ bounds, e0, β, n, precise ξ and covariance initialization
not stated. Conditional choices λmax .995, λmin .95, e0 .5 V, β=1,
n=2, ξ=γ and squared distance to threshold sqrt(.5); normalized
parameter coordinates θ=(R/Rnom,L/Lnom), P0=10 I and projection [.2,4].
Projection is a declared numerical controller guard, not source algorithm
or a fitted change. No gain tuning to force agreement. Model initialization
double R/L where specified; actual plant unchanged.

## Actual results

11×1500 native held periods = 16,500; 43,500 listed physical dwell
segments, 174,000 RK4 substeps, 5,991 online conditional ID updates.
All completed (50 A guard not triggered). Independent stationary exact
max 4.97e−9 A, cost/duty reference 2.27e−13, Eq7 compiled/reference
1.43e−14 V, normalized information update 3.50e−13.
Tail 500 endpoints only; d/q tracking RMS and torque **sampled** p-p
(not actual continuous ripple or FFT).

| Conditional branch | d/q RMS A | endpoint torque p-p N·m |
| --- | --- | --- |
| MPVC nominal | .9951/1.0460 | .2184 |
| IDV nominal | .4565/.7528 | .1294 |
| IDV double R/L | 1.6866/.9639 | .1043 |
| AFFRLS aligned | .3973/.8028 | .0988 |
| AFFRLS literal Eq21 | .5156/.5565 | .0973 |
| AFFRLS stale y | .4711/.8831 | .1824 |
| AFFRLS integrated dq mean | .3606/.8474 | .1057 |

Aligned AFFRLS estimate R=.1890Ω/L=.2761mH, Eq21 literal .1474/.2656,
stale y .68/.2166 with 1193 clipped updates, mean-voltage aligned
.06213/.27279 despite improved d tracking. The nominal IDV and
double-flux controller paths are identical (no explicit flux + same
declared initial prior), not proof of immunity to plant flux variation.
Literal Eq21 can improve q current relative to aligned in this conditional
physical implementation. Reversed dwell and exact Euclidean projection
change closed-loop behavior; all retained.

Across all actual native traces, exact Euler-equivalent aligned oracle
yields rank2 and true R=.17Ω/L=.27mH (max true residual
2.38e−15 V, max R/L errors ~1.12e−14Ω/2.71e−19H).
The literal Eq21 hybrid oracle residual ≈.35–1.17 V, stale paired row
≈7.8–34.2 V. **Physical applied mean at start angle** with nominal IDV
has true-parameter residual .41665V aligned vs **.15987V literal Eq21**;
wrong-index hybrid can partially compensate continuous-hold vs Euler
approximation and voltage epoch, so do not declare printed equation
wrong or causal candidate universally better. Actual physical-port
least-squares can give implausible parameters (e.g. -0.923Ω in double-R/L
case aligned start port); preserve unconstrained estimates and not use
them as physical values. All 99 per-case offline regression results
retained. Source ID method original voltage reconstruction, alignment,
real forgetting-factor gains/limits and raw measurement unavailable.

Original source Table3 simulation and Table4 hardware labels are kept
separately in aggregate. Our endpoint torque p-p and conditional current
tracking are not original measured torque ripple, original THD,
or original full physical controller. No hardware THD synthesized.
No new DOI, scientific acceptance or hardware acceptance.
