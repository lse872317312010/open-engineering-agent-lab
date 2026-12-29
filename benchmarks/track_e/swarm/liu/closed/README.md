# Liu · synthetic closed-loop FOC limits

This independent experiment runs on public OEAL
`1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f`. The algorithm and nominal machine come
from [Yong-Chao Liu, Energies 17 (2024), 2974](https://doi.org/10.3390/en17122974),
Eqs. 1–5, 8, 11–12 and Tables 2–3. The command, loads, sampling choice and 4 A
reference cap are **synthetic**. Use these traces to inspect saturation, recovery,
and loss of tracking. They do not reproduce Tables 4–7.

## Run from the OEAL root

Set `L` to this directory and `OUT` to an unused directory. The study needs no
previous supplementary bundle. The numerical record used Python 3.12.14,
NumPy 2.2.6 and jsonschema 4.26.0.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=src:.:tests
python -m unittest discover -s "$L" -v
python "$L/run.py" --output "$OUT"
python "$L/run.py" --output "$OUT" --verify
```

Verification checks native ledger integrity, view, CSV bytes and every retained row
against the physical and controller equations. Repeating generation into a new
directory permits comparing `liu/result.json` → `raw_sha256` over the full streams.
The manifest and article projection include the outer revision under `source_pin.base`
and hashes for the solver dependencies and this driver. The inherited Track E
provenance keeps its historical base `2afcdca77f75e93babd9d613a26ef5111f49a2e3`
as required by the existing evidence contract.

## Motor and command clocks

All machine, PI and observer states and the preceding mechanical angle start at zero.
Use the nominal rigid PMSM with Rs 1.5 Ω, Ld = Lq = 0.05 H, two pole pairs,
0.314 Wb, J 0.003 kg·m² and B 0.0009 N·m·s/rad. The positive load opposes motor
torque. There is no second inertia in this source model.

The outer controller and current loop run at OEAL's default FOC period of 50 μs.
Each 350 ms trajectory has 7,000 updates. Ten native 5 μs integration steps follow
each command. The averaged inverter has no additional actuation delay. All tick
rows report pre-update states, memory and same-tick commands. A separate endpoint
at 350 ms has no new command. The CSV contains every feedback sample.

1. `liu_loop.reference` uses the rising half of `oeal.trajectories.joint_reference`
   with analytic velocity and right-hand acceleration, then holds 0.08 rad.
   Every move begins at 20 ms. The opposing load changes at 160 ms.
2. `liu_loop.simulate` uses the unwrapped angle difference over the last tick as
   the speed input to CTA, the observer and nominal decoupling. Interior plant
   dynamics use actual speed. `benchmarks.track_e.liu.control` computes the q-axis
   request and memory rates from the old states. Advance z, estimated speed and
   estimated disturbance by their old-state rates times 50 μs. CTA alone disables
   the observer. The standard and modified variants use measured iq per Eq. 8.
   Figure 2 draws iq* instead. The L parameter has inferred units of rad/s³ from
   the rate of z in Eq. 12.
3. In `liu_loop.drive` the native `current_control_step` applies a circular 4 A
   reference limit with id* = 0, followed by the nominal 500 Hz PI, decoupling
   and circular voltage bound 300/√3 V. Back-calculation runs at Ki/Kp = 30/s.
   The cap limits the current request. Actual current can exceed it transiently.
   `average_svpwm` sets the stationary voltage for `oeal.foc._advance_hold`, which
   calls the native stationary RK4 and PMSM right-hand side. The current loop
   uses an average inverter with no switching, quantization or protection model.

## Deliberate operating conditions

| Case | Move | Load after 160 ms | Question |
|---|---:|---:|---|
| nominal | 120 ms | 0.15 N·m | Does the drive track without clipping? |
| rapid | 15 ms | 0.15 N·m | Does it recover after both limits engage? |
| overload | 120 ms | 4.5 N·m | Can the commanded current sustain the load at rest? |

Run every case with CTA, standard STA and modified STA. The modified rapid run clips
current for 189 ticks and voltage for 32 ticks, with 0.598028° peak absolute error.
Its first persistent return to ±0.1° after the move takes 1.4 ms before the load
edge. In overload, sustaining the torque at rest would require 4.77707 A against
a 4 A reference cap, equivalent to 3.768 N·m. All three miss the final tracking
band. This finite-horizon result uses a simulated current reference and implies
no hardware limit, damage threshold or proof about stability.

The first tick of motion has zero tracking error, zero speed and zero memory.
For move duration T the required q current is 0.04(π/T)²/314. Clipping first
occurs on the short-duration side of 17.729033 ms. With Kp = 50π and Ki = 1500π,
the unsaturated current corresponding to the initial voltage bound is
300/(√3 (Kp+Ts Ki)) = 1.10100628 A. Its duration boundary is 33.792486 ms.
`checks.first_tick_boundaries` records the native controller at both neighboring
realizable durations, 354/355 and 675/676 control ticks. The thresholds apply
only on that initial tick. The separate constant-current fixture agrees with
native `simulate_foc` for every motor state and duty in its twenty ticks.

## Raw evidence

The DOI index is `results.json`. The projected `liu/result.json` holds settings,
source hashes, per-run metrics and the OEAL view with run-qualified signal IDs,
units, owner nodes and edges. The nine CSV files accompany that projection.
`ledger/<digest>.json` retains the canonical record. The time to settle is the
first permanent return to ±0.1° within the observed window. A zero means the
window was entirely in band and null means there was no such return. The move
window ends before the load step. The load window ends at the terminal state.
The tail indicator uses the final 20 ms including the endpoint.

Independent checks compare the analytic reference, both limiters, stationary
voltages and duties, measured-current observer updates, PI back-calculation,
mechanical momentum, flux and angle balance. These are implementation checks.
No theorem for the sampled implementation or scientific acceptance is asserted.
