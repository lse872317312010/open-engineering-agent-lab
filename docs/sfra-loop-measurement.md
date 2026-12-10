# Sampled loop measurement results

This is a simulation witness, not a recipe for an energized drive. See the
[frozen contract](sfra-loop-measurement-contract.md) for sample timing, loop-break
definition and validity gates. The tool only adds a test fixture. It reuses the
OEAL current PI and state derivative instead of creating a controller or SFRA library.

```sh
python -m pip install numpy==2.2.6
PYTHONPATH=src python -m unittest discover -s tests -p test_sfra_loop_measurement.py -v
PYTHONPATH=src python -m benchmarks.sfra_loop_measurement --output outputs/sfra
```

1. **Identical tracking is not identical feedback.** In the exact scalar 20 kHz
   toy, both tracking responses match to numerical precision, yet the analytic
   return-ratio crossings/margins are 1.954 kHz/89.75° and 3.486 kHz/67.83°.
   Closing the loop and injecting at the pre-delay actuator node recovers
   the distinct loops. At 2.5 kHz their input-disturbance gains are 0.284 and
   0.218 in the model's units. A reference-only reconstruction using
   `T/(1-T)` would assign both the first loop.
2. **Reference weighting is a different design choice from feedback.** In the
   +7000 rpm fixed-feedback case with one sample of pre-hold delay, reducing β
   from 1 to 0.5 changes the 2.5 kHz q-reference gain from 0.880 to 0.445;
   the measured return matrix is unchanged on the grid. The direct cross term's
   magnitude is about 0.302 at that point, so this is not two independent
   scalar loops. All phases and matrices are retained in the output.
3. **A clean magnitude curve can be wrong.** Artificially reporting U one tick
   late adds 45° apparent phase lag at 2.5 kHz with no magnitude change. The
   epoch guard rejects that record. Copying a mixed-axis experiment produces
   a rank-one matrix and is rejected; an independent noncommuting test checks
   that the return ratio is input-side `C_y P`, not `P C_y`.

Across three declared cases, eight tones, and paired injection amplitudes, the
complex estimates matched the analytic sampled model (largest local difference
under 1.4e−8). OEAL dq derivative/RK4 agrees independently with the single
exact SPMSM hold step within 3e−11 A. These are discrete open/closed path
observations for known fixed test models, not universal 2DOF performance,
multiloop margins, safe injection amplitude, or board measurements.
The raw CSV snapshots use the forward/2.5 kHz/β=1/0.05 case and preserve all
d/q trial signs, sampled current, controller output, total requested actuator
input and applied hold command. Positive and negative cases run in CI.
