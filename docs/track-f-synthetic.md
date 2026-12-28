# Track F: reproducible synthetic witnesses

This isolated benchmark contains only original synthetic inputs and independent mathematical implementation. No author measurements, weights, publication graphics, or third-party source snippets. Native OEAL is used for thermal dynamics, joint RK4 dynamics and static PMSM torque/current derivative. No training, hardware or scientific acceptance is implied.

After copying the candidate benchmark, test and documentation to the OEAL tree, run:

    PYTHONPATH=src python benchmarks/track_f_synthetic.py /tmp/oeal-track-f-new
    PYTHONPATH=src python tests/test_track_f_synthetic.py

A fresh output directory is required. Output summary and two raw CSVs are generated on demand. The two thermal probes use the same synthetic four-state / two-boundary RC operator mapped from native six-node thermal graph. TNN normalization is 100 °C per unit and fixed 0.5 s. Sheng Eq4 reports directly in SI. Independent scalar reference, native rates and initial-state affine error propagation agree numerically; Euler vs exact ZOH disagree by 1.5134 K on this fixture, deliberately preserved. These are not held-out predictions.

## Paper-specific closure gates

### TNN — 10.1016/j.engappai.2022.105537

- [Paper preprint](https://arxiv.org/html/2103.16323v2); [author's repo](https://github.com/wkirgsn/thermal-nn); [author issue](https://github.com/wkirgsn/thermal-nn/issues/10) confirms training code, not pretrained weights. Dataset DOI points to a specific Kaggle version; primary original license/download unverified in this environment. No author data distributed here.
- Next: immutable dataset version, primary rights metadata, hash, profile split and training environment, then independent training and checkpoint hash. Verify parameter count/topology discrepancy 1511 vs 1525, input scaling and test metrics. Fresh training is independent replication, not the original model.

### OLTEM — 10.3390/ai6080173

- [Primary article](https://www.mdpi.com/2673-2688/6/8/173) cites unversioned Kaggle data and no checkpoint. Recurrent Eq4 operator reproducible with supplied learned coefficients; SC-SE maps, feature mapping (10 vs 13), hidden width (112 vs 128), exact train/validation/test profile partition and preprocessing not established.
- Next: immutable dataset/license; distinguish architecture variants with complete input order and maps, train with separated profiles, compare original metrics. No fitted accuracy claimed.

### Dual-layer two-inertia MPC — 10.3390/en18236113

- [Primary article](https://www.mdpi.com/1996-1073/18/23/6113): observer equations and pole assignment available; Eq20 cost settings and predictive optimization not fully reported. Previous observer-bank conditional mismatch not resolved by inventing weights.
- New synthetic model closes executable simulation gap: finite-alphabet exact enumerator, horizons 3/2, toy cost Q/R, fixed estimated load in prediction, explicit None for infeasible rather than clipping, native RK4 plant. Three banks use synthetic gain and positive exponentially-smoothed innovations, distinct from unknown paper Eq20 settings. Commands generated from bank fusion, with current applied command compared to one-sample-stale command in classic bank. Results per-unit synthetic, not authors' trace. Measured shaft maximum 0.5543 under synthetic limit 0.6, N=250; max exact-discretization/native RK4 one-step difference 1.19e-7; estimated load MAE 0.02455 vs stale 0.04133. Out-of-range state has no feasible candidate. Forecast includes terminal state check. Actuator model direct torque, no current controller or voltage feasibility.
- Next: original MPC Q/R, constraints timing (incl. k=0/terminal), horizon clock, explicit-region optimization or exact solver formulation, fusion denominator/window/gain/reset policy and raw records. Independently assess matched-error discrepancy; do not use synthetic settings as scientific gate.

### Saturation-aware MTPA — 10.3390/electronics13040699

- [Primary article](https://www.mdpi.com/2079-9292/13/4/699): current-dependent fitted magnetic map and Eq20 support static current circle optimization. Prior graphical comparison has unresolved nominal vs identified Ld. Benchmark uses independently selected synthetic coefficients, not prototype fits. Analytic derivative includes q-dependent flux and inductance derivatives; circle roots checked against dense grid and native static torque. Native frozen-parameter current derivative at steady voltage within 4.45e-12 A/s.
- Tested independent feasibility boundary: same torque-optimal requests at 50, 300, 900 rad/s mechanical speed, 48 V synthetic bus and Vbus/sqrt(3) ideal dq limit. 40/60 points violate voltage limit despite satisfying current circle and stationarity. No MTPV/current loop/hardware claim. Out-of-fit requests rejected. Static secant inductance is insufficient to construct dynamic differential inductance; no such substitution occurs.
- Next: verify Ld nominal/identified baseline, measured dq flux/current/voltage/speed/torque data, angular offset and deadtime scaling, validated 2D flux Jacobian and inverter limits. Only then compare torque gain or dynamic FOC.

All scientific gates remain not_evaluated and integration admission blocked. Source-only opt-in benchmark; no new CI workflow or auto-build.
