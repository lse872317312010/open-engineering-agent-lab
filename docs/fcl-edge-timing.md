# FCL event timing: shadow-load versus guarded in-half update

Use the [frozen timing contract](fcl-edge-timing-contract.md) and the same OEAL
current PI, decoupling and SVPWM in both branches. The new piece is a deterministic
compare-event and edge ledger, not a general solver. For this narrow check, the
existing Python functions and a separate dq plant integration suffice: the
existing Simulink FMU pulse check does not model guarded compare admission.

```sh
python -m pip install numpy==2.2.6
PYTHONPATH=src python -m unittest discover -s tests -p test_fcl_edge_timing.py -v
PYTHONPATH=src python -m benchmarks.fcl_edge_timing --output outputs/fcl-edge
```

## Closed-loop observations (fixed gains)

Elapsed time is from the reference-step sample to the first physically revised
ideal PWM transition attributable to that command. Not the first register write,
and not a measured gate edge. The post-step q-axis metric uses the 740 sampled
points, including the first sample at the command step. Both run for 4 ms.
Dashes mean that the particular step command was rejected by the compare fence,
not that the total response stopped.

| Synthetic case | Shadow edge (µs) | Guarded edge (µs) | Shadow q RMS error (A) | Guarded q RMS error (A) | Guarded immediate / late / range |
|:--|--:|--:|--:|--:|:--|
| 0 rpm, +1 A | 6.995 | 1.995 | 0.138062 | 0.135488 | 544 / 0 / 0 |
| 0 rpm, +5 A | 5.170 | 5.170 | 0.696094 | 0.698142 | 346 / 20 / 0 |
| +7000 rpm, +1 A | 5.325 | 5.320 | 0.371271 | 0.372830 | 30 / 661 / 108 |
| −7000 rpm, −1 A | — | — | 0.606993 | 0.606857 | 26 / 649 / 124 |

Unchanged words are not included in the last column. The +7000 rpm first-edge
difference is one 5 ns model clock, from different preceding currents/duty
rounding; neither command was applied in its sample's half-carrier. Never
interpret that row as an FCL latency gain. The imposed compare fence and
modulation are part of this synthetic result, not a recommendation on how much
voltage to reserve. Reverse rotation uses the same initial electrical angle,
not a phase-mirrored closed-loop fixture.

## Negative controls and evidence

- At clock 240, replacing a pending rising edge at clock 600 with a request for
  clock 160 loses the whole rising pulse in the unguarded equality comparator.
  The ideal up-half pole area is then 0 V·µs, instead of 96 V·µs if preserved.
  The late request's 201.6 V·µs target is already infeasible as specified.
  For the mirrored falling edge, missing the edge instead leaves the pole high
  for the entire half, giving 240 rather than 144 V·µs.
- The two-direction 124,002-case timing grid tests equality at both readiness and
  guard; 22,420 naive overwrites eliminate the only transition, versus zero for
  the guarded timing rule. The grid is not a failure-rate estimate. Invalid
  comparisons or ADC/angle epoch identities are tested separately.
- Ideal phase states are integrated between actual compare events and use the
  exact stationary SPMSM hold solution with rotating back-EMF. The independent
  dq RK4 reference, with ≤0.25 µs steps and the same switch event times, agrees
  within 1e-8 A. This validates integration on the specified schedule, not
  physical fidelity, switching loss, or target-motor bandwidth.
- `summary.json` carries fixture parameters and hashes of eight full CSV traces.
  The traces distinguish the boundary and in-half writes, first divergent pole
  level, first revised transition, applied line volt-seconds, and command epoch.
  For a final active word, the edge delta compares it with the word that it
  replaced at its commit stage (either boundary or in-half). The published
  workflow retains the raw traces, executing revision and tools.
- No estimator bank, 2DOF, delay retuning, measured aperture, device dead time,
  FPGA synthesis or hardware safety is covered. The next useful comparison
  separates modulation headroom from admission latency first, and then varies
  only the 2DOF reference/disturbance path or the slow parameter bank, not both.
