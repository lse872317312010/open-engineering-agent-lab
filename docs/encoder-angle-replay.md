# Long-frame encoder: angle-error replay at ADC and voltage epochs

Reproduce the [frozen comparison](encoder-angle-replay-contract.md) with Python
3.10+ (no extra dependencies):

```sh
python -m unittest discover -s tests -p test_encoder_angle_replay.py -v
python -m benchmarks.encoder_angle_replay --output outputs/angle
```

The exact timestamp cutoffs follow a fixed-shadow scenario from #108, not its
plant or an FPGA implementation. This is a small clocked comparison of existing
polynomial extrapolation and the standard two-state constant-velocity Kalman
equations, not a general estimation framework. A canned plant would not replace
the known independent angle truth or test causal receive cutoffs. ODrive's
[open FOC implementation](https://github.com/odriverobotics/ODrive/blob/master/Firmware/MotorControl/foc.cpp)
is one example of computing angle for distinct current and PWM epochs. It does
not establish the rotor truth, voltage centroid, or firmware architecture of
the target joint design; no proprietary encoder or servo is assumed.

## Six untouched holdouts

Electrical-degree P95 in method order: two-point line / raw three-point quadratic /
two-state CV. The first 400 µs are fixed warm-up. The density 1e-8 deg²/µs³ minimized
pooled training error across the frozen grid before testing; no holdout fitting.

| Fixture | Park absolute angle P95 (° el.) | Voltage absolute angle P95 (° el.) |
|:--|--:|--:|
| +7000 rpm | 0.168 / 0.388 / 0.067 | 0.192 / 0.477 / 0.072 |
| −7000 rpm | 0.147 / 0.341 / 0.068 | 0.167 / 0.425 / 0.073 |
| Acceleration sign reversal, ±300,000 rpm/s | 0.155 / 0.323 / 0.130 | 0.173 / 0.398 / 0.147 |
| Fast ±2.1M rpm/s pulse | 0.269 / 0.353 / 0.532 | 0.334 / 0.439 / 0.625 |
| Invented 0.05° el. 144th mechanical-order ripple | 0.241 / 0.636 / 0.080 | 0.274 / 0.779 / 0.087 |
| Asynchronous transport faults at −6500 rpm | 0.170 / 0.413 / 0.068 | 0.190 / 0.478 / 0.073 |

The observer improves five P95s at each epoch here, but lags on the fast
acceleration pulse. Do not select a filter based on steady rotation alone or add
unfiltered acceleration to the inner loop. Any further candidate should recover
the strong-acceleration holdout without losing the noise and missing-data controls.

**Coverage matters:** 920 Park and 920 voltage requests per scored fixture.
Transport admitted 892 and 890 respectively, with 16/18 stale and 12/12
reacquisition requests unscored; no wins are claimed on unobservable intervals.
A valid late fresh frame was accepted; the corrupt, repeated and older arriving
frames did not advance state. Predicted voltage age is relative to actual encoder
aperture, not to frame receipt. Read the retained sample and deadline ledger,
including frames received after the scored run, before interpreting P95 and max.

## Independent controls

- With the middle sample missing, actual elapsed 60 µs gives exact constant-speed
  angle; dividing by the advertised 30 µs gives +14.7° error at the 95 µs target.
- At 30 µs encoder spacing and a 45 µs horizon, ideal uncorrelated sample noise
  gains are 2.915× and 7.087× for raw line and quadratic. The pure 0.05° coherent
  ripple alone gives 0.200° and 0.575° peak: an error spectrum matters even at
  constant shaft speed. The table also includes white noise and varying horizons,
  so these two metrics are not interchangeable.
- True d-axis projection at 10 A estimated-frame q and 2.1° angle error is
  −0.366 A even if estimated d reports zero. This is a coordinate identity, not
  a measured current or closed-loop prediction. The raw CSVs contain angle
  residual and projected d for all three methods, and summary includes maxima.
- The specialized CI job stores both frame and angle CSVs, version, executing
  Git SHA, summary, all trace hashes, and requires deterministic replay. Frame
  identities/apertures and the scripted 5 µs deferral are fixture inputs; actual
  transport latency, noise spectrum, computation deadlines and FPGA STA are not
  measured. No power stage, fixed-point controller, feedback delay or product
  bandwidth claim here.
