# Speed control, sampled feedback and delayed current recovery

[Interactive drive and field review](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-speed-feedback) · [Parent drive](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-loaded-drive)

The original 36 simulations test how feedback changes speed tracking and current release in the moving public SPMSM_001 model. The sampled speed experiment and the current pulse are separate tasks. The pulse bypasses the speed PI. A successful pulse does not establish speed tracking.

The preregistration is `4cd015d` ([contract](contract.json)). After seeing the initial trajectories, `2482beb` specified [two further diagnostics](followup.json) before their implementation. The computation, verifier and packaging code are frozen at `56661baec65e39b4cd15d7616b4cc7e8e3f8d412`. The raw archive includes the checked source snapshots and an internal SHA256SUMS. See [evidence/index.json](evidence/index.json) for the whole-archive digest and per-trace byte ranges.

## Reproduce from the extracted replay.zip

Use a clean Python 3.12 environment at the archive root. No network or solver is needed after installing requirements. The reference used Linux, Python 3.12, NumPy 2.2.6 and SciPy 1.15.3.

```sh
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum -c SHA256SUMS
python experiments/hu_speed/test_feedback.py .
python experiments/hu_speed/study.py check expected
python experiments/hu_speed/witness.py expected native
python experiments/hu_speed/study.py run fresh --jobs 4
python experiments/hu_speed/study.py audit fresh
python experiments/hu_speed/test_records.py fresh --expected expected
```

To repeat the nine magnetostatic solves, supply a built xFEMM executable and a new directory.

```sh
python experiments/hu_speed/witness.py expected new-native --solver /path/to/femmcli
python experiments/hu_speed/witness.py expected new-native
```

In the repository, point the study and test programs at the extracted kit with `--sources kit`, the native audit with `--kit kit`, and the boundary tests with `test_feedback.py kit`. Regenerate a new package with `python experiments/hu_speed/bundle_speed.py build fresh kit new-native new-evidence`. Use `bundle_speed.py check new-evidence` to verify member checksums, waveform ranges and the derived index.

## What runs

- `study.py` crosses forward, reverse and encoder-wrap fixtures with two integration resolutions. The original wrap trajectory started at 359.25° and was held out when defining the original inputs. It was already observed when designing the predictor. It is not an independent validation of that extension.
- `drive.simulate` advances the parent finite-bus, dead-time, free-shaft and copper thermal models. The plant interpolates periodic **static** FE data from the pinned public motor. Its dq domain is ±0.6 A in d and ±1.5 A in q. Each 50 µs tick issues two PWM compare words. The first half uses the prior second word and the second half uses the newly issued first word. Physical integration splits every switching dwell once or twice.
- `Feedback.sample` supplies the control calculation with either instantaneous truth, current codes or 25 µs old codes. The signed 12-bit phase A/B range is ±2 A, bus input is 0–16 V and the mechanical encoder has 18 bits. The third phase follows KCL. Differentiate modular counts over 20 ticks using actual aperture times. Until then use the declared initial speed. The first delayed acquisition uses the initial snapshot.
- For speed tests, `Feedback.command` calls motulator's two-degree-of-freedom SpeedController at 1 kHz. With J = 0.002 kg m², α = 100 rad/s, K = Jα and Kt = 0.39288 N m/A, set τ = clip(K(ω* − 2ω) + u, ±0.88 Kt), u ← u + 0.001α(τ − u + Kω), u₀ = Kω₀. Hold iq* = τ/Kt for 20 inner ticks. The nominal Hu design speed stays fixed at ω₀.
- The pulse uses the parent voltage-bias release controller. The six additional delayed pulse reruns propagate the quantized dq measurement by the nominal Hu half-step i⁺ = g i + b(v − e), with v reconstructed from the first compare counts issued in the **previous** tick, measured bus and sampled angle. Advance the angle by the measured speed times 25 µs. Actual diode decisions, next rail voltages and true endpoint currents are unavailable to this calculation.
- `inspect_speed.py` rebuilds sensor apertures from switching endpoints, reconstructs codes, the PI recurrence, control words, clocks and gates, and checks field, momentum and energy closure. The reference uses a separate implementation of the controller and physical residuals. `test_records.py` challenges the verifier with 18 mutations. Checks of simulated performance and of reproducibility are distinct.

The nominal Hu FSCD core follows [Hu et al.](https://doi.org/10.1109/TTE.2025.3619989), OEAL source `3983d39bfdd1a55cc12dc948160798e97aacfc8e`. The outer loop, saturation release, measurement model, predictor and thresholds are engineering extensions. The [motulator](https://github.com/Aalto-Electric-Drives/motulator/tree/9971fcb77a08cc8d1f1603554a047ff5a59291e9) controller and carrier source files carry their MIT license. The field and bridge are pinned at `85c2322c3c9c6e2766e8f3e15cf7325fea71b1c7`. The kit includes the Pyleecan license.

## Fixed gates and observations

Speed is scored at the final 200 true mechanical tick endpoints of a 41 ms run. The reference changes at 1 ms. All three conditions must hold together. Speed RMS error ≤ 0.12 rad/s, peak absolute error ≤ 0.20 rad/s and peak phase magnitude strictly below 0.95 A. The pulse gate requires a final-quarter mean q current within 10% of ±0.8 A and entry into the 50 mA dq band within 2 ms after release, sustained at all control samples through 12 ms. For pulses the phase review and switching endpoint ripple are reported separately. Missing sustained entry is censored.

| Task and feedback | Passed / run | Interpretation |
|---|---:|---|
| Speed, ideal / codes / delayed | 0 / 18 | Even ideal sensing misses tracking. All phase reviews pass. |
| Pulse, ideal / codes | 12 / 12 | The original signed pulses survive quantization here. |
| Pulse, 25 µs delay | 0 / 6 | Pulse delivery passes but the current does not stay in band. |
| Follow-up pulse, same delay and prediction | 6 / 6 | Control-sample release at 0.20, 0.20 and 0.25 ms. |

All 21 paired verdicts agree between resolutions. This checks gate stability, not general numerical convergence. The original 36 raw records were byte-identical on the combined rerun. Four ideal pulses preserved all 58 parent channels. The maximum DC and thermal energy residuals were below 1.3e−14 J and 4.6e−11 J respectively, against 1e−8 J.

For each refined, quantized speed run, select the first post-step switching endpoint with the most opposing signed electromagnetic torque. At that angle run the original xFEMM model with actual currents, zero currents and (0, ±0.88 A) aligned with the requested step. The last setting is a reference-limit diagnostic, not a bound on instantaneous current.

| Fixture | Mechanical angle | Native actual / zero / reference-limit torque (N m) |
|---|---:|---:|
| Forward | 11.010° | −1.113 / −1.476 / −1.130 |
| Reverse | 48.401° | +1.166 / +1.524 / +1.176 |
| Wrap | 11.035° | −1.817 / −1.480 / −1.134 |

Native and interpolated torques agree in sign at these nine points. The local opposing torque at zero current is larger than the incremental torque available at that q reference. These samples do not establish impossibility over an entire revolution. Before changing PI gains or the operating envelope, verify the zero-current torque against mesh refinement, air-gap integration, geometry, periodicity, scale and a separate work-based calculation. Check available kinetic energy across the resulting angular barriers. Further delay compensation needs unseen operating points and sensor noise.

Evidence level is `model_simulated`. These tests do not cover analog front-end filters, hardware jitter, elastic mechanics, transient FE eddy currents, full thermal equilibrium or device safety. No hardware or formal stability claim is made.
