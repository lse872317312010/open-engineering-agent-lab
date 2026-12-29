# Kahsay synthetic sampled closed loop

**DOI [10.3390/en18081914](https://doi.org/10.3390/en18081914).** This study closes the selected f7 speed loop through OEAL’s current controller, inverter and nine-state PMSM joint. It tests the consequences of two disturbance-observer wirings, imperfect actuation and finite sample periods. The electrical drive is synthetic. The paper uses two DC machines and neglects the inner-loop dynamics in its simulation analysis. No claim of paper performance, hardware equivalence or formal stability follows.

## Standalone replay

Use public OEAL at **1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f**. From its root, set `D` to this directory, either in the package or at `$PWD/benchmarks/track_e/swarm/kahsay/closed`. No older supplemental files or publisher images are needed. The main study requires OEAL’s Python dependencies. The reference build used Python 3.12.14, NumPy 2.2.6 and jsonschema 4.26.0. The separate current/axiom report invokes Lean 4.29.0 with Std.

```sh
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:.:tests
python -m unittest discover -s "$D" -v
python "$D/run.py" --output "$B/evidence/kahsay" --verify
python "$D/precision.py" --output "$B/checks/kahsay-fine" --verify-against "$B/evidence/kahsay"
python "$D/witness.py" --output "$B/evidence/kahsay" --report "$B/checks/kahsay-pi.json" --verify
```

For a fresh run, use new directories. The second pair of full-window runs costs more than the short unit tests because it uses ten plant substeps per inner tick.

```sh
OUT=$(mktemp -d)
python "$D/run.py" --output "$OUT/output"
python "$D/run.py" --output "$OUT/output" --verify
python "$D/precision.py" --output "$OUT/precision"
python "$D/precision.py" --output "$OUT/precision" --verify-against "$OUT/output"
python "$D/witness.py" --output "$OUT/output" --report "$OUT/witness.json"
diff "$B/evidence/kahsay/SHA256SUMS" "$OUT/output/SHA256SUMS"
```

`run.py` hashes the reviewed main files and host sources. The inherited Track E provenance still names its own earlier base. The outer record identifies the newer main SHA and the actual native file digests. `--verify` recomputes stream layout, clock checks, actuator consistency, metrics, graph and content-addressed ledger identity from the retained data. Generating into a new directory re-executes native dynamics. Exact binary hashes depend on the numerical environment.

## Input and physical binding

* [Kahsay, Derugo, Szabat and Katsura, Energies 18 (2025), 1914](https://www.mdpi.com/1996-1073/18/8/1914), Eq. 1, Figs. [3](https://mdpi-res.com/energies/energies-18-01914/article_deploy/html/images/energies-18-01914-g003-550.jpg) and [4](https://mdpi-res.com/energies/energies-18-01914/article_deploy/html/images/energies-18-01914-g004-550.jpg), Eqs. 6–8, Tables 5–6 and §4 supply the normalized mechanical model, f7 gains, speed target, time constants and load step. The paper does not establish the simulated input profile, exact observer settings or discrete implementation. The target’s [ref. 63](https://www.mdpi.com/1996-1073/17/19/4786) develops the PI feedback structure. A [separate related study, pp. 114–115](https://www.red.pe.org.pl/articles/2025/6/19.pdf#page=3), [10.15199/48.2025.06.19](https://doi.org/10.15199/48.2025.06.19), supplies the sensitivity setting a = 1 and p = 90/s.
* Choose speed base Ω = 100 rad/s and torque base M = 1 N·m. For T₁ = .203 s, T₂ = .285, .570 or .855 s and T꜀ = .0026 s, use J₁,₂ = M T₁,₂ / Ω, K = M/(Ω T꜀). These give 0.00203 and 0.00285, 0.00570 or 0.00855 kg·m², and 3.846153846 N·m/rad. Native `ideal_joint` provides the 1:1, lossless mechanical port. In per unit, T₁ω₁′ = mₑ−mₛ, T₂ω₂′ = mₛ−mL and T꜀mₛ′ = ω₁−ω₂.
* Synthetic PMSM values come from `oeal.studies.MOTOR` with the above inertia and zero viscous drag. R = .3 Ω, Ld = Lq = .8 mH, flux = .03 Wb, seven pole pairs. Native electromagnetic torque is Kt iq, Kt = .315 N·m/A. Keep OEAL thermal parameters and ideal average inverter. All electrical, mechanical, observer and integrator states start at zero, including the pending voltage. Winding, case and board temperatures start at 25 °C. The host stops if an OEAL thermal limit is reached.
* Run 0–3 s. The speed target is 0.5 p.u. or 50 rad/s. The usual synthetic request is 50(1−exp(−t/0.20)) rad/s. The chosen shape is a sensitivity hypothesis. `step` applies the same target immediately. Opposing load steps from zero to 0.65 N·m at t = 1.5 s and remains applied. No source data are fit by this executable.

## Sampling and feedback

`kahsay_loop.py:execute` implements the dynamic command host. Native `run_joint` provides a fixed q-reference interface. The host reuses its plant, control and integration primitives, changing the requested q current and the opposing load on their declared clocks. The unshaped-start test compares all nine physical states at every sample of its first 4 ms to an equivalent fixed-reference `oeal.multiphysics.run_joint` invocation.

1. At each 500 µs speed sample read ω₁ and the realized electromagnetic torque from the native motor state. All values within the outer controller are per unit. Use e = r−ω₁, u = kp e + I−k1 m−k4 d with kp = 21.9292, ki = 121.84/s, k1 = −.0481 and k4 = −.0010 s from Table 5. The two feedback terms are subtracted together as in Fig. 3. Request iq* = M u / Kt and id* = 0. If radial reference clipping and the error would push the outer integral farther into clipping, hold I. Otherwise set I_next = I + ki · 0.0005 e. This conditional integration is a synthetic extension. The current PI handles its own voltage anti-windup.
2. For the Eq. 1 interpretation use v = ω₁−h, T₁h′ = mₑ−m+q₁v, m′ = d+q₂v, d′ = q₃v in `benchmarks.track_e.kahsay.observer`. The coefficients are T₁(2a+1)p, −T₁(2a+1)p² and −T₁p³. Advance one RK4 observer step with measured speed and actual torque held over the speed interval. The next speed update consumes this prediction. The signal d is a separate state. `rate_term_nm` records M k4 d. In particular, no commanded torque or true shaft measurement enters either observer. `drawn` removes mₑ from the h equation and places c mₑ in m′ as depicted in Fig. 4. Set c = 1/s solely as a dimensioned version of the visible numerical addition. At exact stationary speed v = 0, this route forces m = 0 under nonzero load. The direct comparator uses the true shaft torque and relative speed with the same f7 gains and no observer. Its estimate channels report these ideal signals.
3. At each 50 µs current tick use `oeal.current_control.current_control_step`, native decoupling, bandwidth and tracking rate 2,000/s, and radial limits on current request and dq voltage. The normal values are 10 A and 48/√3 V. The emitted dq command is transformed using the sampled rotor angle. The previous stationary αβ pair is applied for this interval, giving one inner tick of delay. The current command is updated ten times per outer interval. The configured fixed iq step is unused. The speed command supplies the input.
4. `oeal.multiphysics.rk4` advances `coupled_rhs`, which calls native `joint_rhs`, thermal equations and the inverter model. Use 50 µs RK4 on the complete case matrix for computational cost. `precision.py` compares against the native 5 µs default over the full 0–3 s nominal and overload windows at unchanged current and speed clocks. These thresholds describe numerical sensitivity only.

## Data and validation

`evidence/kahsay/result.json` maps each run to its graph, configuration, metrics, raw CSV, inner NPZ and ledger hash. The 6,001-row CSV is sampled at the speed clock. Each 60,001-row NPZ contains the full current-clock stream as `samples`, with field names and SI units in `runs[id].inner`. Use `np.load(path, allow_pickle=False)`. The inner columns also appear verbatim every tenth tick in the outer record. The last row reports terminal physical state and integrator memories, with the latest held commands and flags. There is no control update at that endpoint. Reported clipping counts use only active ticks. `enabled` denotes permission for the speed integral to update.

`kahsay_checks.py:audit` checks the speed law, delays, limits, matrix-polynomial expansion of the sampled observer, clock alignment and impulse balance. The load sign is challenged by also accumulating the opposite sign. `witness.py` reconstructs every dq command, native vector limit and both current PI memory updates, with omitted decoupling and omitted voltage tracking as negative controls. The tests on `Boundaries.lean` check normalized-to-SI algebra and two equilibrium implications. The checked axioms are propext, Classical.choice and Quot.sound.

Each input and plant condition has an identically driven, perfect-state f7 comparator. `pairs` reports the direct-versus-observer discrepancies. For the last 200 ms of nominal or recovered branches require mean absolute load speed error below 1 rad/s and shaft feedback error below .02 N·m. The stress criteria require mean absolute speed error above 10 rad/s with the corresponding active limit, or mean absolute observer bias above .6 N·m with speed error below 1 rad/s. These are explicit synthetic diagnostics.

* At a steady 0.65 N·m, ideal current tracking requires 2.06349 A. The clipped 3 A condition has positive steady torque headroom. Overload limits the request to 1.5 A, equivalent to .4725 N·m. The proof of insufficient torque assumes actual iq ≤ 1.5 A. A current reference cap alone does not guarantee this inequality in a transient.
* At 50 rad/s, the rotating q-axis back EMF term is 10.5 V. At a 12 V link, available radial voltage is 6.9282 V. Even if id reaches −10 A, steady vq is at least 7.7 V when R iq ≥ 0. The formal result assumes these current and equilibrium premises. It does not exclude a different field-weakening strategy outside that envelope.

## Numerical findings and boundaries

The input cap applies to the requested current. In the 1.5 A overload, measured iq reaches 1.500286 A and even the largest observed electromagnetic torque is only 0.472590 N·m. The load therefore lacks torque support through the tested closed loop. The normal, clipped and overload cases share the same 50 rad/s target, plant and load. The 3 A case recovers while the 1.5 A case loses speed.

The 5 µs comparison preserves the 50 µs current period and 500 µs outer period. The largest absolute deviations on the **6,001-sample outer grid** are

| Condition | Motor speed (rad/s) | Load speed (rad/s) | Measured iq (A) | Motor torque (N·m) |
|---|---:|---:|---:|---:|
| Nominal | 2.491e−8 | 1.926e−8 | 5.891e−8 | 1.856e−8 |
| Overload | 1.082e−6 | 1.033e−6 | 1.713e−7 | 5.396e−8 |

No current or voltage clipping flags changed in these two runs, even on the full inner grid. That comparison covers the nominal and overload examples only. The measured thermal, control and mechanical values in these files are all simulated. No experimental uncertainty or scientific acceptance is inferred.

Across 15 cases the records cover 90,015 outer samples and 900,000 active current updates. The following values use active current ticks for peak requests, measured iq and limit flags. The last column is MAE of the shaft estimate against the native shaft torque over the final 200 ms.

| Observer case | Final load speed (rad/s) | Matched direct final (rad/s) | Peak iq request / measured (A) | Current / voltage limited ticks | Shaft MAE (N·m) |
|---|---:|---:|---:|---:|---:|
| nominal | 49.99977 | 49.99976 | 4.055 / 4.055 | 0 / 0 | 0.00001638 |
| two_x | 49.99992 | 49.99991 | 6.083 / 6.083 | 0 / 0 | 0.00001641 |
| three_x | 49.99998 | 49.99998 | 7.810 / 7.810 | 0 / 0 | 0.00001648 |
| clipped | 49.99966 | 49.99966 | 5.749 / 3.000 | 2240 / 0 | 0.00001618 |
| overload | −7.93312 | −7.85703 | 40.281 / 1.500 | 37680 / 0 | 0.16047 |
| low_bus | 29.71986 | 29.71986 | 19.265 / 4.055 | 52970 / 56185 | 0.00000375 |
| step | 49.99978 | 49.99977 | 34.808 / 10.004 | 1430 / 0 | 0.00001638 |
| drawn | 49.99977 | 49.99976 | 4.002 / 4.002 | 0 / 0 | 0.650015 |

The drawn wiring shows why final speed alone cannot validate an observer. Its shaft estimate is near zero while the nominal closed loop estimates about 0.65 N·m. Both matched controllers fail to sustain target speed at the 12 V and 1.5 A limits. The conclusion is conditional on this synthetic drive and tested loading schedule.

Across the full current-clock reconstruction, the worst voltage and current-controller memory residuals were 3.56 × 10⁻¹⁵ V and 1.78 × 10⁻¹⁵ V. Omitting decoupling changed at least one sample by more than 6.56 V in every run. Omitting back-calculation reached 0.3058 V error on the 12 V case. The largest mechanical impulse residual across all runs was 2.79 × 10⁻⁵ N·m·s using trapezoidal integration at the current clock.
