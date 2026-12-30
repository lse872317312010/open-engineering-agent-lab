# Bach, Kieu, Van (2026) DCC-MPCC conditional native study

DOI 10.48084/etasr.17634, publisher PDF CC BY 4.0, 10pp. Source exact PDF SHA
and extracted page5 SHA pinned. Native importer succeeds but PDF text glyphs
are damaged; the scalar Eq14–17 transcription is separately visually checked,
bound to exact PDF identity, and compiled rather than silently rewriting source.

Eq16 estimates `Td = Ts*(m0-p0)/(m1-p0+m2-p1)` from measured and previously
predicted q currents. Eq17 applies `m0 - Td/Ts*(m1-p0)`. Cancellation makes
ratio undefined; negative/out-of-clock values can occur even with known
fractional true delay. The OEAL experiment records these cases and falls back
to uncorrected current rather than silently clipping. Guard 1e-9 A, initial two
history ticks and fallback are engineering choices, not author behavior.
Compensation of d by the common q-axis delay is the Fig5-inferred analogue;
printed Eq14–17 are q only. Eq18 and Eq6 cost used to select eight inverter
switching states. Duplicate zero vector tie is first candidate. Source
prediction memories are selected predicted endpoints, not measured currents.

Source Table I R=.11Ω, Ld=Lq=.97mH, ψ=.1119Wb, p=4, inertia .0016kgm²,
B=.0002024Nms, Udc=460V. 15Nm, initial 94rad/s, fixed dq reference (0,
(15+B*94)/Kt), free subsequent mechanical motion. Ts=50/100us and true
fractional delay=.2/.5 are explicitly engineering fixtures, because author
Ts, physical delay, PI gains and recorded trajectories are unavailable.
Stationary active old vector on [kTs,kTs+Td), selected pending vector on
[kTs+Td,(k+1)Ts), exact source R/L/flux and native OEAL stationary hold with
independent higher-resolution RK4 local check every 50 periods. Three
branches: SS uncorrected, source q ratio + common d analogue guarded, and
oracle actuation-time state under known delay; all share same cost/horizon and
sample-angle voltage projection. Oracle not source algorithm; compensation
changes state but does not infer unknown author timing. Metrics tail sample
vectors/torques, not physical switching event THD or exact author ripple.

Separately, Fig8 startup zoom labelled ms extends to 4ms; if source labels
33.7/33.7/32.8Nm represent global positive startup torque caps, source Eq4
plus inertia yields minimum time to labelled speed115/113/110rad/s even
ignoring load >5.36ms (with stated 15Nm >9.66ms). Conditional inconsistency,
not author-error assertion; unknown time-axis/gains/full trajectories remain.
Author reports only simulation, not hardware measurement; no claim original
numerical reproduction or complete source model confirmation.

```sh
PYTHONPATH=src:. python -m benchmarks.bach_delay_current_compensation \
  --source-pdf /authorized/source.pdf --out new-local-run
OEAL_BACH_SOURCE_PDF=/authorized/source.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_bach_delay_current_compensation.py
```
