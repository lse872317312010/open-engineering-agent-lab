# Leggate / Kerkman 1997 scoped PWM edge replay

DOI 10.1109/41.564157. The exact journal edition (IEEE TIE 44(2), 191–197)
is readable as indexed Penn State CiteSeerX online text. Original journal PDF
bytes and author raw waveform are not available; the source manifest pins our
manual technical transcription, not the publication binary. The co-author's
separately uploaded 8-page draft contains the alternative carrier-rate CR
description, not the final journal's twice-carrier-reload TCR.

## Reproduce locally

From the repository root with the package dependencies installed:

```sh
PYTHONPATH=src:. python -m benchmarks.leggate_pbdtc > leggate-receipt.json
PYTHONPATH=src:. python -m benchmarks.leggate_pbdtc --trace-only > leggate-trace.csv
PYTHONPATH=src:. python -m benchmarks.leggate_pbdtc --verify leggate-receipt.json --verify-trace leggate-trace.csv
python -m unittest discover -s tests -p test_leggate_pbdtc.py
```

The CLI writes only stdout and recomputes from source-bound equations. Verification
replays the computation rather than trusting a stored self-description; the
optional saved trace check compares its exact bytes to newly generated trace
bytes. Keep the two output files local as desired. No downloader, publication
PDF, third-party code or measured records is included.

## Domain and limits

- Source test parameters: 2 microsecond dead time, 4/10 kHz carrier, 10 Hz
  fundamental. Normalized unit DC bus and imposed sinusoidal phase currents
  are synthetic; source induction motor circuit data and bus unconfirmed.
- Native average SVPWM computes synthetic requested duty; separate source-bound
  stateless compiler instances are tied to the two carrier periods and the two
  compensation variants. For the journal TCR, distinct down/up sign decisions
  correspond to carrier start and midpoint. The draft CR uses one down sign.
  Ideal-edge-sign oracle alternatives are diagnostic, not deployable timing.
- Explicit complementary gate/diode event evaluation independently checks the
  delayed-edge equation. Zero sign, crossing in either blanking interval, and
  pulse/compare margins are rejected, not clipped or treated as successes.
  This sufficient guard is conservative; it is not a complete hardware
  minimum-pulse specification.
- The CSV retains every attempted pulse, including rejected rows and stale
  polarity cases. The reported fundamental ratio is computed on each method's
  own admitted paired subset; it is not a common-mask whole waveform or the
  paper's published measured harmonic suppression.
- No current detector, nonlinear device capacitance, actual bridge, motor
  dynamics, current loop, original numerical or independent hardware
  acceptance is claimed. In particular the paper's measured subharmonic
  reduction is outside this replay.
