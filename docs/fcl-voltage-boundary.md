# An immediate FCL update is conditional on voltage and on edge age

[Contract](fcl-voltage-boundary-contract.md) · [#108 scheduler and plant fixture](https://github.com/lse872317312010/open-engineering-agent-lab/pull/108)

In the ideal center-aligned fixture, the differential volt-seconds depend
on the compare differences. To translate all three compare words into
`[l,h]`, a common offset must lie between `l−min(C)` and `h−max(C)`.
This succeeds exactly if the word span fits. The inscribed circle limits
a rotating voltage vector at every angle, while the hexagon vertex only
describes a favorable angle. The continuous voltage that fits all angles
is `Vdc*(h-l)/(H*sqrt(3))`, with H the half-carrier count. This is not an
upper bound for every selective FCL scheduler.

## Pinned result: 48 V, 100 kHz, 1.2 µs ready, 20-tick guard

| Required opportunity | Compare window | All-angle magnitude | Maximum at favorable angle |
|---|---|---:|---:|
| Fixed shadow launch | [20,980] | 26.60 V | 30.72 V |
| Immediate, all new edges ahead, up or down separately | [260,980] / [20,740] | 19.95 V | 23.04 V |
| Same compare words satisfy both immediate windows | [260,740] | 13.30 V | 15.36 V |

At 7000 rpm, 10 pole pairs and 3 mWb, the zero-current back-EMF is 21.991 V.
The 36,000-angle continuous check fits through the full rotation for fixed
shadow, at **17.12% of angles** in the single-extremum all-new-edges window,
and at no angle for the strict same-word dual case. The ideal +1 A, id=0
demand is 23.050 V; the 9.6 mV difference from the single-window vertex is
small, model-specific, and not a measured margin.

## Actual admission is a second gate

At equal quantized targets, we replayed 2,880 independent half cases per
policy (±7,000 rpm, zero/±1 A, up/down). Centered selective and
centered-then-common-offset both admitted **156/2,880** changed vectors in
the same half (84 back-EMF and 72 load cases). All 252 additional
back-EMF offset opportunities hit the **old changed-edge** deadline.
Deferred commands retained their original fixed words and next-boundary
line area. Out-of-range targets are rejected, not clipped into a passing
test. The selective scheduler can update some vectors outside the
all-new-edges interval when the early leg's compare is unchanged.

This negative result does not establish that common-mode relocation can
never help. A constructive up-count witness with old [280,590,900] and
target [200,500,800] hits the deadline with [260,560,860]; down-count has
a mirrored positive control. Exact line areas agree but individual pole
edge placements can differ. An independent clock-by-clock oracle checks
line area and change-time statistics against event integration. Minimum
first-edge clearance from the boundary is a one-sided ideal metric,
not ADC aperture or settle verification. A separate effective plant
voltage delay requires chronological replay and actual sampling geometry.

**Architecture use:** keep selective FCL as an opportunity paired with a
fixed-shadow fallback, not a global reduced-voltage mode or mandatory
same-word immediate update at both extrema. Reject a candidate before
comparing controllers if it cannot deliver the required voltage at its
required epoch. ADC/timing measurements and a stateful comparison with
realized volt-seconds remain separate. For the schedule-specific
latency/modulation motivation see [TI SPRACL1B](https://www.ti.com/lit/an/spracl1b/spracl1b.pdf);
its 10 kHz examples are not this fixture's hardware evidence.

```sh
PYTHONPATH=src python -m unittest discover -s tests -p test_fcl_voltage_boundary.py -v
PYTHONPATH=src python -m benchmarks.fcl_voltage_boundary --output outputs/fcl-voltage
```

The JSON adds the nine carrier/deadline envelope combinations.
`dense.csv` records geometry and `half_replay.csv` preserves each
scheduler decision. Line areas are signed logical high ticks: multiply
by 0.24 V·µs per tick at 48 V and 5 ns. The activity centroid is computed
relative to holding the old three words, not defined as an equivalent
pure delay.
