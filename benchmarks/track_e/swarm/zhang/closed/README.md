# Zhang IP / IPF under sampled current control

[Zhang, Xie, Hou and Wang, Machines 13 (2025) 573](https://www.mdpi.com/2075-1702/13/7/573) · [Published correction](https://www.mdpi.com/2075-1702/14/12/1507).

This electrical closure uses the paper's Table 6 mechanics and equations. The full sampled drive is an OEAL experiment. It is not a reconstruction of the rig. The companion cross-check archive treats the continuous ideal-torque model, angle readout and Fig. 14–19 image uncertainties separately.

## Run

From the public OEAL checkout at `1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f` with this additive patch applied, use a clean output tree. The individual CLI only needs the OEAL Python environment.

```sh
export PYTHONPATH=src:.:tests PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
Z=benchmarks/track_e/swarm/zhang/closed
R=$(mktemp -d)
python "$Z/run.py" --inputs > "$R/inputs.json"
python -m unittest discover -s "$Z" -v
python "$Z/run.py" --output "$R/zhang"
python "$Z/run.py" --output "$R/zhang" --verify
python "$Z/work_check.py" --output "$R/zhang" --report "$R/work.json"
python "$Z/work_check.py" --output "$R/zhang" --report "$R/work.json" --verify
python "$Z/refine.py" --output "$R/fine"
python "$Z/refine.py" --output "$R/fine" --against "$R/zhang" --report "$R/delta.json"
python "$Z/refine.py" --output "$R/fine" --against "$R/zhang" --report "$R/delta.json" --verify
```

The two six-run folders `normal` and `stress` each contain a standard Track E ledger, index, manifest and `zhang/` projection. This keeps each original document below OEAL's 64 MiB reader limit. No sample or signal was removed. The top `result.json` is a checked join of both projections. A fresh run integrates every test. The main verifier rechecks the ledger, source binding, native baseline, controller identities, impulses, times and all metrics from retained samples.

## Mechanical and controller model

* Figure 12 shows the two-motor platform. Figure 13 shows the controller with angle-based speed feedback and a current loop. Section 6 gives approximate stiffness 2.33 N·m/rad, JL = 0.000130 kg·m² and Jm = 0.000130, 0.000178 or 0.000232 kg·m². Use `R=JL/Jm` before rounding and `ωa=√(Ks/JL)`. The nominal demand is 50 rad/s. The load edge is at 0.3 s.
* Equation 1 has `Jm ωm′=Te−Ts` and `JL ωL′=Ts+TL`, where `Ts=Ks(θm−θL)`. Native `joint_rhs` subtracts a resisting output torque. Hence `TL=−load_nm`. The reused `ideal_joint` has unit ratio, zero damping and zero friction. The electrical fixture supplies `Te` through `coupled_rhs`. There is no ideal torque bypass here.
* Use `benchmarks.track_e.zhang.design` with `a=ζ₁=.95`, a sensitivity value from §5. For IP the second damping ratio is `b=R/(4a)`, `Kp=2Jm ωa(a+b)`, `Ki=Jm ωa²`. For IPF let `v=√(1+R)`, `b=(v+1)/(2−(v−1)/a)−1`, `ω=ωa√v`, `g=1+2(a+b)`. Then `Td=1/(ωg)`, `Ki=Jmω⁴/(ωa²g)` and `Kp=Jmω³/ωa²`. Kp has units N·m·s/rad and Ki has N·m/rad. These are the equation branches in Eqs. 13–16 and 28–36. For the normalized R=.75 example Eq. 30 gives Kp/Jm ≈1.521523/s, in conflict with the .521 entry in Table 3. The rig study does not substitute the printed value.
* Start with unwrapped angles, preceding angle, speeds, currents, both PI memories, outer integral, lag and pending voltage zero. Start all temperatures at 25 °C. Both control loops sample at h=50 µs. Read `y=(θm[k]−θm[k−1])/h`. Use `u=z−Kp y`, `z⁺=z+h Ki(r−y)`. IP requests u. IPF requests pre-update f and then sets `f⁺=u+(f−u)exp(−h/Td)`. The outer integral is intentionally unclamped. The first nonzero torque request occurs at tick 1 or 2 respectively.
* The synthetic non-salient PMSM uses OEAL's `studies.MOTOR` electrical parameters. `Kt=1.5pψ=.315 N·m/A`. Request `id*=0` and `iq*=T*/Kt`. The static `FOCConfig.iq_reference_a` is unused during speed control. Set dq PI gains to `L·1000/s` and `Rs·1000/s`. Use measured speed for decoupling and the true speed in the plant. Native `current_control_step` limits the current reference radially to 15 A, integrates from its prior state, then limits the commanded voltage to Vdc/√3, with 1000/s back-calculation. Actual current can exceed the requested cap.
* Use 48 V nominal. The inverter has zero ripple, dead time and device drop. The new stationary αβ vector is dispatched one control tick later. The held vector is transformed at each native RK4 stage. Ten 5 µs plant steps per hold update dq variables, both inertias and three temperatures. Check the winding and board stop thresholds at every tick. Thermal shutdown is outside this experiment. A separate `run_joint` fixed-command baseline agrees exactly for all 601 × 16 values in each of three electrical settings.
* Test 0–0.6 s, applying a constant opposing synthetic step of one ampere equivalent (0.315 N·m) from tick 6,000. The recorded terminal row has no dispatch. Controller states advance through the last interval and new-command columns retain the previous command. Held αβ and derived terminal voltage expose the pending vector. The logged peak_voltage_v includes this last undelivered sample. The discrete audits exclude terminal actions. Every CSV records all 12,001 rows and 41 columns, with units and per-column timing in the ledger.

## Decisions and counterexamples

The initial and post-load intervals both include the continuous state at 0.3 s. Persistent return is the first sampled instant after the last excursion of either speed outside ±5% of the command, up to that interval's end. Report null if still out at the end. The separate status requires both speeds inside the band over the final 50 ms.

| Setting | IP initial / load return, ms | IPF initial / load return, ms | Final load speed IP / IPF, rad/s |
|---|---:|---:|---:|
| Equal inertias | 73.90 / 70.55 | 45.80 / 40.50 | 50.0013 / 50.0000 |
| Jm = 178×10⁻⁶ kg·m² | 95.00 / 88.70 | 51.30 / 45.80 | 50.0030 / 50.0000 |
| Jm = 232×10⁻⁶ kg·m² | 117.25 / 93.45 | 51.40 / 46.75 | 49.9702 / 50.0000 |
| 0.75 A reference cap | 129.35 / — | 108.50 / — | −43.8700 / −46.2645 |
| 12 V bus | — / — | — / — | 29.0434 / 28.5566 |
| 200 rad/s demand | — / — | — / — | 126.4014 / 126.1046 |

The last three stress cases use equal inertias. Each changes one setting. For the current case the required 1 A exceeds the 0.75 A cap. A fixed-sign external torque keeps acting when speed reverses. It does not behave like passive friction. The voltage cases exceed the nominal zero-d-axis steady-state voltage capability. The test does not attempt field weakening. None of these excitation levels or current limits is attributed to the authors.

`assess.py` reconstructs both references, lag, integral by telescoping the angle differences, dq PI and back-calculation, voltage vector rotation, delay and angular impulse from output columns. The separate `work_check.py` integrates measured torque times motor speed and the opposing torque times load speed, preserving one-sided load edges. It compares the work against kinetic plus elastic energy at every tick, with a reversed-sign counterexample. The 0.1% of peak energy band is a post-run regression check. It is not a mathematical integration-error bound. The tests include a reversed load convention, invalid clocks, missing edge, mislabeled unit, exact onset of voltage/current limiting and last-exit cases. `refine.py` halves only the integration step for the equal-inertia IPF case and all three IPF stress cases. It compares all columns at identical ticks with a numerical tolerance of 10⁻⁶ in each column's unit, plus exact clock and clipping flags.

A measured current loop, encoder processing, sample policy, mechanical losses, actual load magnitude and time-aligned raw recordings are required to bind hardware performance to this model. The original Track E component status remains unchanged. The separate completed sampled loop only establishes what this synthetic host executed.
