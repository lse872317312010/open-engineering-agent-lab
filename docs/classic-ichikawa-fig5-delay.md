# Classic3.3 Ichikawa Fig5 independent common-delay compatibility diagnostic

Original institution-hosted IEEE TIE 2006 vol53 pp363–372,
DOI10.1109/TIE.2006.870875, local exact 10-page PDF 274133 bytes
SHA256 3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998.
Fig5 printed p369/PDF7 SPMSM speed change, not a new observer simulation.
TableII: pole pairs 2, 5kHz inverter, 200µs sampling. Prose 500→1000→500rpm.
Earlier Fig4 position, Fig6–11 parameter and filter studies preserved.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_ichikawa_fig5_delay \
 --pdf /absolute/exact.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_ICHIKAWA_FIG5_PDF=/absolute/exact.pdf \
 python -m unittest discover -s tests -p test_classic_ichikawa_fig5_delay.py
```

Poppler/Pillow optional for actual source; 300dpi crop (180,970,1060,1580).
Use six disjoint windows x230–255,365–399,440–470,550–590,628–655,700–735;
avoid vertical grid lines ±3px, dark threshold100, require ink in every
retained column and reject ROI-edge clipping. Source full ink extrema and
±2px independent tick/ink uncertainty, not statistical or sensor error.
Separate speed error tick zero430/+100 at367, electrical angle error
zero500/+20 at430. Measured and estimated speed curves visually separated
62–65.5px at both steady plateaus, labeled 200rpm drawing shift.
Do not treat drawing shift as measured error: +200rpm overlaps 0/6 error
boxes. Source absolute sample values/time alignment unavailable.

Condition only a pure mechanical time lag τ under nominal linear 250rpm/s
ramps (source 2s/div, approx two-second ramps), steady 500/1000rpm.
Ramp window speed ranges inferred from plotted nominal line endpoints,
not author raw trajectory. Δω = sign aτ, Δθ_el = sign 6 p (nτ−aτ²/2)
in degrees with n in rpm, p=2, possible unknown constant angular bias.
These are prescribed local kinematics, **not** author's EEMF/PI observer,
not general transport-delay bound and not practical tuning advice.
Conditional native RK4 each local lag interval using table 200µs and
half-clock grids, independent exact quadratic integral; 3384 steps.
Native-vs-analytic max angle difference 1.99e−13deg; speed residual retained.
No interpolation of original raw curves.

Six speed-error graphical boxes accept 14 conditional sign/delay branches
(0/1/3/5/10/25/50 ticks, ± sign). Low-angle and high-angle source conditions
at nominal 500/1000rpm yield conditional upper |τ|=2.02886ms if a common
constant angular bias and pure time delay hold, not source delay estimate.
One low plateau calibrates permissible angular bias; other five windows
held. Marginal per-window envelope overlap is insufficient: the SAME bias
must belong to intersection of all six windows' admissible bias intervals.
Both signs for 0/1/3/5 ticks have nonempty intersection; both signs for
10/25/50 ticks fail. Positive 10 ticks overlaps all 5 held windows
separately yet has no common bias, explicit negative retained.
No-bias and both signed branches reported separately.

Exact source/core/benchmark pins, fresh exclusive staged output; native
replays initial OPENBLAS_NUM_THREADS=1 and =9 byte-identical on reviewed
runtime, result SHA256 a7b9c0155e3dd3f97d049a7bad4f609009987d8ed5f22c3f53f913661463c9e2.
No source image/raw data redistributed. Unknown sign, phase offset,
observer dynamic states and speed/angle synchronization remain blockers.
No author delay/observer inference, no scientific or hardware acceptance.
