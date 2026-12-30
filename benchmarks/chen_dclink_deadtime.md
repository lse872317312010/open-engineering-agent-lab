# Chen/Zhang/Hong 2026 DC-link current estimator: conditional PWM aperture check

Exact source peer-reviewed Appl. Sci. DOI 10.3390/app16105087, publisher PDF
CC BY 4.0. The strict PDF source importer rejects four text-layer control glyphs
on page 8. Raw extraction bytes and offsets are retained by digest and the
strict failure remains; the exact PDF is separately pinned, visual Eq8/Eq15
transcription compiled with the existing scalar model. No automatic cleaning.

Source Eq8 uses carrier compare references (not upper high duties); with
balanced phase currents, `-sum((1-duty)*i) == sum(duty*i)`. Source Eq11–15
leads to a dead-time relative duty loss `Td/Ts * sum(abs(i))` for fixed signs,
unclipped pulses and frozen currents. Independently test Table2 using Fig3
geometric sector angles: five of six printed columns have a negative dwell at
midpoint. Another table-code permutation matches native unordered dwell lengths,
not active vector assignment; do not infer source code. Table4 printed absolute
coefficient mismatches the duty-loss identity for 26/36 sign/sector probes;
permuting columns alone cannot remove the mismatch count. Eq13 power-invariant
scale differs from Eq14 amplitude-invariant scale by sqrt(3/2); Eq15/8 native
uses amplitude-invariant coordinates. Preserve ambiguities, no author error.

Source Table5 R=.02Ω, Ld=9.8mH, Lq=21.9mH, flux=.1Wb, p4, J=.0002kgm²,
switching 5kHz; dead time source0/3/6µs. 610V is rated voltage, not verified DC
bus. Here 610V is an engineering DC proxy; d-current choices −46.7/−36.5/0A
and q-current from source torque relation, zero friction (not disclosed).
At each selected initial rpm/torque/phase, one isolated native PWM interval,
not a speed/current PI experiment, with load=torque. Source's original phase,
speed PI/weakening trajectory, thresholds, current-sampling epochs, DC
capacitor current, switching transients and hardware data are not available.

Reference native center-aligned SVPWM duty uses Eq15 pre-comp voltage on PWM,
while Eq8 uses the unmodified PI/reference voltage as paper specifies. For
comparison retain uncompensated PWM, stale sign one epoch before sample,
wrong compensated estimator port, start current vs midpoint current. Actual
upper conducting intervals use ideal fixed diode sign: delay rise by Td when
positive and extend fall by Td when negative; infeasible pulses and linear
circle voltage requests rejected, no clipping presented as a success. Events
integrate continuous PMSM state in native stationary holds; Simpson DC charge
from actual phase currents, independently check power identity at nodes and
higher-resolution augmented RK4 direct phase dynamics/charge at 3/36 phases.
Crossing of phase sign at quadrature nodes invalidates the frozen-sign model;
retain crossings as conditional diagnostics but exclude them from fixed-sign
metrics. No claim continuous positivity between all nodes. Relative metric
uses an engineering |I_dc|>=1A guard and is not the author's hardware metric.

```sh
PYTHONPATH=src:. python -m benchmarks.chen_dclink_deadtime \
  --source-pdf /authorized/source.pdf --out new-private-run
OEAL_CHEN_SOURCE_PDF=/authorized/source.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_chen_dclink_deadtime.py
```

Source hardware reported max relative errors1.89/2.04/1.99% at 500/1000/1800rpm;
retain context, not independently verified, and do not claim original paper
reproduction or full closed-loop implementation. No original PDF or traces
are redistributed. The engineering 610V voltage-circle failures at 1500/1800
and 80Nm are not a general physical impossibility result for the author setup.
