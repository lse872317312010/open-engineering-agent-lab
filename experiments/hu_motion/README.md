# Moving SPMSM_001, two PWM updates and causal current recovery

This is a software-in-the-loop transfer experiment for the Hu et al. FSCD current controller (DOI 10.1109/TTE.2025.3619989). The baseline implements the published dual-word core. Bounded return, memory tracking and the voltage-bias observer are OEAL controller variants. The experiments use the Park/Clarke conventions, voltage limits, sampled-current timing and mechanical sign conventions of the project's Sul drive-control track.

[Interactive curves, field solution and raw CSV](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-loaded-drive) · [Locked-rotor reference](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-public-motor-field)

## Registered comparisons

The initial 32 traces use the two signed 0.8 A pulses, two rotor states, three controller modes, two dwell resolutions and eight zero-dead-time ablations. The publication preserves the initial registration at Git revision `3efc3ce`. After observing its failed release gates, revision `23d09b1` registered a 20-trace follow-up with a causal voltage estimator and a third operating point. The original 32 waveform files reproduced byte-for-byte after adding this variant.

| Initial shaft state | Mechanical angle | Applied load | Winding / case | Dead time |
|---|---:|---:|---:|---:|
| Forward, +6 rad/s | 7.5° | +0.020 N·m | 25 / 25 °C | 500 ns and 0 ns |
| Reverse, −9 rad/s | 52.3° | −0.030 N·m | 65 / 25 °C | 500 ns and 0 ns |
| Follow-up holdout, +11.5 rad/s | 31.25° | +0.025 N·m | 45 / 25 °C | 750 ns |

The first five 50 µs samples request zero. Samples 5–44 request signed q current. Sample 45 releases the command. The recovery window lasts 12 ms. The joint gate requires the last ten pulse endpoint q samples to average within 10% of target and the sampled dq norm to enter 50 mA by 2 ms and stay there through the final endpoint. A missing settling time represents a right-censored observation. A separate metric applies the same persistence check to every switching integration endpoint. The 0.95 A phase peak is reported separately.

## Coupled models and observable signals

| Model | Inputs and physical configuration | Outputs driving the next model |
|---|---|---|
| Controller | Measured dq current, ideal encoder angle and speed, measured DC voltage, q command. The nominal 1.35 mH, 0.34716 Ω and 0.06548 Wb model uses design electrical speed fixed to four times the initial shaft speed. | Two dq words, return latch and horizon, compare registers, optional bias estimate. |
| PWM and bridge | 20 kHz triangular carrier from motulator v0.25.0, 4096 quantization intervals, measured-bus centered SVPWM, configurable blanking, ideal conducting rails. Commands are quantized at issue using predicted latch angles. | Half one loads the preceding tick's second word. Half two loads the current tick's first word. Diode rail follows the start-of-substep phase current during blanking. |
| Electrical field and mechanics | Pyleecan SPMSM_001, 12 slots and 8 poles. Public xFEMM flux/torque map on 91 angles × 3 d × 3 q nodes. Current domain ±0.6 A d, ±1.5 A q. A native periodic angular spline and bilinear current interpolation drive an implicit Faraday/rotor momentum solve at each subdivided gate dwell. Shaft inertia 0.002 kg·m² and damping 0.00001 N·m·s/rad. | Three phase currents, dq currents, αβ flux, torque, two gap-field components, actual rotor angle and speed. The load remains signed and fixed as the shaft accelerates or reverses. |
| Supply and winding | 10.8 V unilateral source with 1 Ω, 80 µF capacitor, 12 V receptive branch with 2 Ω. Copper resistance is 0.3 Ω at 25 °C and rises by 0.393%/K. Winding/case heat capacities 60/200 J/K, winding-to-case and case-to-ambient thermal resistances 0.8/2 K/W, ambient 25 °C. | Live bus/current feedback, two temperatures, phase resistance, copper and cooling heat. Electric, mechanical and thermal balances are checked using the raw endpoints. |

The field geometry and source ordinates come from the public model. The supply, load, inertia, thermal constants, ideal sensors and switch characteristics are engineering fixture assumptions. The native finite-element witness is a single magnetostatic re-solve at a moving endpoint. The trajectory uses the FE lookup table. Ideal rails omit semiconductor conduction and switching losses. The 14.25 ms pulse experiment measures fast electrical behavior and initial-temperature effects. Long-duration thermal equilibrium, speed-loop tracking, hardware timing and dynamometer performance remain open.

## Causal voltage estimation

The observer reconstructs the previous tick's two planned stationary voltages from already latched compares and the previous bus sample. Using the sampled shaft angle and rate, it predicts the next dq sample with the same two-half nominal dynamics. For half-step current coefficient g and voltage coefficient b, the common bias measurement is (predicted current − measured current) / [b(1 + g)]. An exponential filter with a 0.30 ms time constant and a 4 V vector limit updates the bias. The nominal equilibrium plus this bias centers the bounded-return calculation after release. The physical outputs inside a switching interval are unavailable to the observer. Before release the candidate uses the original Hu dual-word law.

## Results at two substeps per switching dwell

With 500 ns blanking, the previous bounded-return controller did not maintain the sampled 50 mA band in any of the four signed replay cases. All four zero-dead-time replays of that controller also remained outside the sustained band. At a moving peak of 0.79137 A q and 52.02541° mechanical, the native xFEMM solution gave 0.557015 N·m versus 0.556461 N·m in the table. The flux-vector difference was 2.570 µWb.

| Operating point | Target | Bias candidate pulse tail | Candidate sampled settling | Original Hu sampled settling |
|---|---:|---:|---:|---:|
| Forward | −0.8 A | −0.7803 A | 0.25 ms | censored |
| Forward | +0.8 A | +0.8020 A | 0.20 ms | censored |
| Reverse | −0.8 A | −0.8067 A | 0.20 ms | censored |
| Reverse | +0.8 A | +0.7733 A | 0.25 ms | censored |
| Holdout | −0.8 A | −0.8060 A | 0.30 ms | 0.30 ms |
| Holdout | +0.8 A | +0.7767 A | 0.15 ms | 0.20 ms |

The candidate delivered the specified pulse and sustained the recovery band in all six refined operating-point/sign pairs. All 22 paired refinements agreed on their joint verdict. The largest phase-current endpoint across all 52 traces was 0.83842 A (rounded upward). At the two holdout targets the candidate settled at every integrated edge from 0.2921 and 0.1419 ms respectively. These endpoint and sampled gates quantify different parts of the ripple.

## Replay

Download and extract `replay.zip` from the interactive workbench or the sibling evidence directory. From its extracted root, with Python 3.12, run

```sh
python -m pip install -r requirements.txt
python replay.py check-published
python replay.py run --output repeat --jobs 4
python experiments/hu_motion/test_motion.py repeat --sources .
python replay.py field --solver /absolute/path/to/femmcli --output recaptured
```

The first four commands use the bundled table, pinned field and controller sources and unmodified motulator carrier module. Native field recapture additionally requires the xFEMM CLI. The raw native geometry, solution, solver script/log, density image and archived hash are included. Each case contains one-dimensional NPZ columns at the control, PWM half-period and physical switching clocks. The browser exports each clock independently. Archive member hashes and trace byte ranges are published in `index.json`.

For repository development, use an extracted kit as `--sources` for `drive.py`, `audit.py` and `native.py`. The dedicated CI executes the current repository implementation. For a user-defined magnetostatic point the parent workbench provides the point runner and the geometry/material choices. The next engineering question is transfer to a speed-command loop with sampled/quantized sensors and inverter nonidealities while retaining the current and thermal gates.

## Run your own drive case

The workbench's custom-case form exports a recipe and the standalone [runner](custom.py). Place the runner beside the extracted replay kit or pass its location through `--kit`. A [sample recipe](user-example.json) compares the original Hu core with the bias variant at 18° mechanical, +7 rad/s, 48 °C and 625 ns dead time. The geometry, 50 µs controller, 40-tick pulse and 12 ms recovery window are shared with the published comparisons.

```sh
python custom.py user-example.json --kit /path/to/extracted-kit --output my-drive.json
python custom.py my-drive.json --kit /path/to/extracted-kit --check
```

The result is a portable JSON file containing the recipe, independently audited per-controller scores, checksummed compressed raw arrays and any field-domain stop details. The workbench reads it locally and can overlay the original controller, export each time base, or turn any moving endpoint into a native field request. Custom cases appear separately from the 52 registered traces.
