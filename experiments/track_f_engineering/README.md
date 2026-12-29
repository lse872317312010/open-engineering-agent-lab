# Track F · Paired engineering checks

Run from an OEAL checkout containing the [reviewed F ancestry](../../docs/track-f-checkout.md)
and [prior supplement](../track_f_supplement). The integration target is
`f84cd00b226294a5c8d50afad767a129e7cb7adf`. Use the [Track F research environment](../track_f/README.md)
with Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0 and jsonschema 4.26.0 for byte replay.

```sh
export PYTHONPATH=src:. PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m experiments.track_f_engineering outputs/f-engineering
python -m experiments.track_f_engineering outputs/f-engineering --verify
python -m unittest discover -s experiments/track_f_engineering -v
```

Generate into a new directory. Use the same optional `--doi` on both commands to isolate one
paper. Verification regenerates only these short checks, validates the producer's ancestry
and compares all files including provenance, raw data, ledger, views and file inventory.
A different library build can change floating-point bytes. For a numeric-only check of
an existing stream, call `verify(read_trace(path))` using the corresponding model module's
`verify` and `replay.read_trace`. That check alone does not verify provenance or the UI.

Open `index.html` offline. Each DOI links to a structural view, equations, parameters and
case-specific precomputed samples. Directed ports show selected dependencies, including
endpoints fed back at the next tick. Full columns, units and original clocks remain in
each ledger's stream descriptor and referenced CSV. Two heat views share one CSV.
The three checks leave the historical adapters, fixed cohort and admission decisions untouched.

## What is paired

* [Wróbel, 10.3390/en18236113](https://www.mdpi.com/1996-1073/18/23/6113).
  Each command/load profile and 0/1-tick queue runs PI and observer MPC on two independent
  copies of the same shaft. Both use motor speed only, the same five torque levels and the
  same actual endpoint tests. PI uses rigid-pair pole placement and conditional integration.
  MPC uses the benchmark's 25 move pairs and weights. Only MPC predicts constraints.
  We first exercise the synthetic benchmark, then freeze both designs and substitute the
  §6, Table 3 [stand parameters](../track_f/wrobel/source.md) in OEAL's SI shaft model.
  The speed base is rated rpm converted to rad/s, torque base is Jω/T1 and stiffness
  is J/(T1 Tc). Ten 0.5 ms RK4 substeps keep the same 5 ms command and measurement clock.
  The schedules were chosen for regime coverage. A refusal ends both records before
  applying a new command. Partial prefixes have no full-run score. A nominal forecast can
  miss a real simulated endpoint violation. No continuous-time safety or hardware claim.
  The independent reference uses the closed-form oscillator, a separate observer update,
  exhaustive move ranking, and the RK stability polynomial for discretization error.
* [Yan, 10.3390/electronics13040699](https://www.mdpi.com/2079-9292/13/4/699).
  Use [published curves](../track_f/yan/source.md), two Ld choices, Table 1 resistance,
  pole pairs and DC link. Check the same peak current radius, positive iq marker support
  and ideal SVPWM linear limit Vdc/√3. A half-bus check illustrates a different limit.
  Only paired zero-d and Eq. (21) requests contribute torque differences. Branch 2 searches
  the supported id ≤ 0 arc at that radius. An empty arc does not exclude smaller currents.
  A second angular parameterization bounds the possible optimum gap numerically to 1e−7 N·m
  and checks dq power and inverse duty. No calibrated flux Jacobian or dynamic weakening.
* [Kirchgässner, 10.1016/j.engappai.2022.105537](https://arxiv.org/html/2103.16323v2)
  and [Sheng, 10.3390/ai6080173](https://www.mdpi.com/2673-2688/6/8/173).
  The OEAL six-node network supplies known input powers and all six calibration temperatures.
  Freeze the scaler and identified coefficients after profile 0. Eight independent 48-step
  holdouts cross cold/hot starts, C × 1/1.25 and G × 1/0.75. They share six power traces.
  Both ports observe their run's case and sink temperatures at k, advance the four targets
  and score k+1. Blind starts use 25 °C for targets only. The two operators share the
  same energy balance. Compare with initial-value persistence and with known C,G multipliers
  applied to the fit. Independent modal evolution, least-squares fitting and direct SI
  recurrence check the streams. No author checkpoint, dataset, training or model ranking.

All references are numerical. Published parameters and derived transcriptions are identified
separately from author measurements. All four retain `scientific_acceptance=not_evaluated`,
`closed_loop_admission=blocked`, `paper_reproduced=false` and `hardware_verified=false`.
