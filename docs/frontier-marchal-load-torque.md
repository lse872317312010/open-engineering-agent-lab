# Marchal et al. — sensorless load torque on public calibration trajectories

[DOI 10.1177/17298806241228371](https://doi.org/10.1177/17298806241228371),
[exact institutional paper PDF](https://backoffice.biblio.ugent.be/download/01HQJ8GBT51K01SHCQF1BD3C85/01HQJ8MC6Q85DGAGHNG89KPFQV)
and [public author repository](https://github.com/Co-Evolve/elastic-actuation-arm).
The paper was reviewed online; local paper PDF bytes were not acquired.
The public author repository HEAD was independently checked out at exact
commit `673965f712ba8a03d75bab8d1db84c50e60c94d0`. The relevant author code and
16 version2 measurement logs are SHA-256 pinned. No code, original logs, or
figure bytes are redistributed. No separate license grant for the data was
established; retain the author's assets as operator-local, read-only inputs.

## Measurement and model scope

The paper describes eight 60-second real-world arm calibration trajectories,
varying payload, PEA and the sweep direction. The public author source
contains the corresponding version2 subset by eight identifiers (1, 3, 4,
6, 7, 9, 10, 12). We use shoulder (joint 2) and elbow (joint 3) only,
as the public parser does, and preserve every sample's own logged time.
There are 152,212 rows across 16 files, including recorded joint angle,
velocity, acceleration and actuator torque. The load torque is **not**
independently measured by a torque transducer in these records; it is the
model-derived quantity computed from the measured input channels. The
source parser converts the angular columns from degrees to radians.

The paper Eq. 7/9/10 specifies the actuator/load torque relation with a
sign-dependent denominator. The corresponding public implementation uses
a torque-to-current conversion and its reported current-equivalent parameters,
tanh(20*v) instead of literal sign(v), and a reversed elbow load coordinate.
We implement that explicitly bounded source code convention in the OEAL
arithmetic DAG. The external tanh/sign are explicit basis inputs rather than
unsupported nonlinear functions inside the compiler. These constants are
specific to the source actuators; they are not generic motor parameter
assumptions or a claim that the source paper uses identical printed units.

The original pure load-torque function, extracted alone from the exact pinned
source file after inspection (no original repository imports or notebook
execution), was separately evaluated in-memory during the independent audit.
On all 152,212 rows its output agreed with the independently transcribed
vector representation to 1.4211e-14 Nm. The committed benchmark never executes
the author code; it verifies its bytes and runs the independent representation.

## Negative cases

304,424 source-conditioned native calculations (tanh and literal signed
alternative) compare to independent vector reference within
1.4211e-14 and 7.106e-15 Nm respectively. The two mathematically different
branches are both retained. On the original measured inputs, replacing only
the source code's tanh with literal sign yields per-file RMS difference
1.349–4.682 Nm, peak 5.382–15.685 Nm; near zero speed
(|v| < .05 rad/s), RMS difference 2.946–8.188 Nm. This is not a measured
error or proof of incorrect author implementation.

Failing to apply the elbow reversal changes the inferred elbow torque by
4.372–29.707 Nm RMS. Treating degrees as radians yields very large numerical
disagreement, 1,048–9,280 Nm RMS. These are explicitly erroneous input or
coordinate witnesses, not plausible measured outputs. The two logged joint
time grids differ by up to 4.002 ms at matching row indices. We use own
timestamps for independent per-joint trapezoid integrals and do not imply
synchronous samples by their equal row counts.

The source paper smooths the measured signals with a Savitzky–Golay filter
and drops first/last 0.1 s for its calibration objective. This benchmark
reports unfiltered samplewise model estimates and explicitly labelled
unfiltered full/trimmed squared-load-torque integral, not the calibrated
MuJoCo NRMSE nor trajectory-optimization objective reproduction. Source
paper reports calibration maximum NRMSE 0.4470, stiff pick/place NRMSE
2.0031 and minimum other transferred configuration NRMSE 0.7401. These
are context only; source optimized trajectories, hardware transfer and
simulator recalibration are not rerun.

## Replay

Acquire author repo at pinned commit. From OEAL:

```bash
PYTHONPATH=src:. python -m benchmarks.frontier_marchal_load_torque --source-root /private/author-repo --out /private/new.json
PYTHONPATH=src:. python -m benchmarks.frontier_marchal_load_torque --source-root /private/author-repo --out /private/new.json --verify-only
OEAL_MARCHAL_SOURCE=/private/author-repo PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_frontier_marchal_load_torque.py'
```

Exact local aggregate SHA-256
`347a267b824ff319e1388b875176de054bab7bc7e0bba899f2887d73bc217a4d`.
No raw log data copied; output includes aggregates only, source-relative
asset names and hashes. No native full robot plant, independent load-torque
measurement, author objective/optimizer replay, or hardware acceptance.
