# Liu fixed24 Test2 conditional local actuation epoch discriminator

Exact publisher VOR DOI 10.3390/en17122974, CC BY4.0, 3120671 bytes,
SHA f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064.
Section 4 and Table 5 source confirmed: 5µs sampling, separate 10kHz inverter
switching, 300V bus, 500Hz PI bandwidth, source Test2 load0→3 Nm at 8s,
J×3, flux×1.1, damping×6. Prior full 6M averaged Test2 paper comparison
and 1.2ms local same-clock windows are unchanged. They do not establish
actual PWM issue epoch; the present study changes only the publication
and application clock, not fitted gains or solver.

Start at7.9999s independently equilibrated to the reference and zero load,
using exactly the original Track E local-probe initial motor, PI and
observer/controller states (not the full-history state at 8s). At first
tick all cases apply identical initial candidate, including the delayed
one; unknown pre-window history is not guessed. Run to8.01s: three laws,
four clock hypotheses, 24,240 total native 5µs integration periods and
2,000 post-step intervals per case. The candidate averaged stationary
vector is recomputed each5µs with source-transcribed Eq8 measured iq and
existing CTA/STA/controller/PI. Actual held stationary vector changes
each5µs, or each100µs with phase0/50µs, or each100µs with phase0 and an
additional100µs application delay. PI next_state remains updated from its
own candidate limit every5µs, not from feedback of the held actuation.
This is a prescribed comparison, not the source's actual PWM semantics
or sampled inverter switches.

Separate candidate computation, last issued command, currently applied
vector and corresponding generation epochs at the load event. Applied
age at event0/0/50/100µs, post-step age ranges0..0/0..95/0..95/100..195µs.
Initial common candidate convention and queue ensure causal application,
no negative ages. Native current cap disabled as in prior, nameplate 4A
peak/RMS unknown; retained endpoint dq magnitude and candidate reference
comparisons not source protection. Same 3Nm jump at each old state gives
−333.333 rad/s² acceleration difference. Independent all-interval
trapezoidal stationary flux and mechanical momentum/angle balances check
the *applied* voltage, not candidate.

Observed local differences versus same-initial-state5µs case: maximum
position difference across branches .0003662°, max speed .004092rad/s,
max dq vector difference .104408A, candidate-to-applied stationary
voltage delta up to50.934V. All post-step candidate voltage-limit counts
and endpoint dq magnitude>4A counts zero; peak endpoint current up to
2.201A. The maximum local 10ms position error ~.5742° is not the full
8–10s peak, nor a settling metric. The local epoch effect does not settle
the prior modified Table5 discrepancy. Initial history, exact source
PWM update/hold/sample phase, switching, limitation and observer state
are unavailable, so no extrapolation to full source dynamics, evidence of
author error, or hardware validation. Retain source theorem bound and
ideal step derivative assumption conflict.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.liu_test2_pwm_epoch /authorized/source.pdf
OEAL_LIU_TEST2_PDF=/authorized/source.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_liu_test2_pwm_epoch.py -v
```
Fresh operator-controlled stdout only; aggregate values, no raw traces.
