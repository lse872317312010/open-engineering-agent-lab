# Liu · continuous twisting position control

Yong-Chao Liu, Energies 17 (2024), 2974, [DOI 10.3390/en17122974](https://doi.org/10.3390/en17122974).
This derived transcription and numerical experiment use the [publisher article](https://www.mdpi.com/1996-1073/17/12/2974)
and its tables and figures ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
The source provides summary metrics but no original controller code or sample histories.

## Model and interpretation

* Eqs. 1–4, Table 2. OEAL's amplitude-invariant dq PMSM with equal 0.05 H inductances,
  Rs 1.5 ohm, two pole pairs, PM flux 0.314 Wb, J 0.003 kg m², B 0.0009 N m s/rad.
  Positive load subtracts from rotor torque. Mechanical angle is unwrapped in rad,
  speed in rad/s. This rigid rotor has no shaft or second inertia. In the nominal
  model, acceleration is 314 iq − 0.3 ω + ρ, with iq in A and ρ in rad/s².
* Eqs. 5–9, 11–12, Remarks 1–2 and Table 3. Let S(x,p) = sign(x)|x|^p,
  sign(0) = 0. For angle and speed errors e,v (reference minus measurement),
  A = 25·400^(2/3) S(e,1/3) + 15√400 S(v,1/2) + z and
  dz/dt = 400(2.3 sign(e) + 1.1 sign(v)). Both A and z have acceleration units.
  The q reference is (A + reference acceleration + 0.3 ω − r)/314.
  CTA alone uses r = 0 and no observer. The two composites use observer states h
  (rad/s), r (rad/s²) and d = ω − h. Then dh/dt = 314 iq − 0.3 ω + r +
  100 S(d,1/2) + a2 d, dr/dt = 300 sign(d) + a4 d. Standard uses (a2,a4) =
  (0,0), modified uses (30,50). Eq. 8 uses measured iq. Figure 2 draws the
  reference instead, tested as a separate branch.
* Two checks preclude a theorem claim. For any admissible H2 ≥ 0, Eq. 10 requires
  a4 > 2 a2² = 1800 even before adding its positive fraction. Table 3 gives 50.
  A load jump also violates bounded disturbance rate at the event. With ideal
  current tracking, substitution in Eq. 6 gives dv/dt = −A − (ρ − r). The
  subtracted auxiliary variable in Eq. 13 must be z + (ρ − r). Its derivative
  has the opposite sign from the printed third line. Actual current lag adds
  314 (iq_ref − iq) to dv/dt. Simulate the command and observer equations directly.
* Section 4 and Figure 1. PI bandwidth 500 Hz gives ωc = 1000π /s, Kp = Ls ωc,
  Ki = Rs ωc by nominal pole cancellation. Use native PI with nominal decoupling,
  zero d reference, 300 V bus, circular voltage limit and average SVPWM.
  Table 2's nominal 4 A is a diagnostic threshold only. No current limiter is
  specified. Back-calculation at Ki/Kp and direct speed measurement are replay
  choices. Recompute control and refresh the stationary hold every 5 μs. Explicit
  old-state increments discretize the outer controller and observer. OEAL RK4
  advances the full PMSM over the hold. The paper's 10 kHz switching pulses and
  speed calculation are unresolved. The averaged binding cannot test switching ripple.
* Tests 1/3 multiply (J, flux, B) by (1.5, 0.9, 2), tests 2/4 by (3, 1.1, 6).
  Controller parameters stay nominal. Tests 1/2 use θref = 2π sin(2πt/5) rad
  with load 0 → 3 N m at 8 s (Figures 3–4). Tests 3/4 use load 3 → 0.5 N m
  at 13 s. Eq. 14's unit step response is 1 − 6 exp(−5t) + 5 exp(−6t).
  Figures 5–6 show 360° → 0° at 10 s and 0° → 360° at 15 s, so the primary
  input starts at 0 and toggles every 5 s from 5 s. The alternate 50% duty
  case toggles every 2.5 s to implement the text's literal 5 s period.

## Independent controls and evidence boundaries

Before simulation check a signed, nonzero motor derivative from Eq. 1, an analytic
stationary d-axis RL solution, controller and observer known answers, both signs
of a load jump, and the Fig. 2 current-input difference. Check the stationary
projection against independent complex rotation. Reject bad units, current clipping,
nonfinite values or mismatch. These checks address implementation consistency.
Tables 4–7 remain external numerical comparisons, with no fitted gains or
acceptance threshold. The tests do not prove finite-time convergence, waveform
equivalence, or a performance advantage.

## Replay and raw evidence

From OEAL commit `2afcdca77f75e93babd9d613a26ef5111f49a2e3` plus this patch,
use the project Python environment. The evidence run used CPython 3.12.14,
NumPy 2.2.6 and jsonschema 4.26.0. The pinned code supplies all motor, PI,
decoupling, average inverter, transforms and stationary integration primitives.
The adapter implements the outer paper equations and their tick schedule.
No second plant, alternate integrator, switching simulation or study registration
is needed. The full run uses three workers. Choose a new path for its output.

```sh
PYTHONPATH=src:. python -m unittest discover -s tests -p test_track_e_liu.py -v
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.track_e.liu --extended extended.json
PYTHONPATH=src:.:tests python - <<'PY'
import json
from test_track_e_liu import audit_run
with open("extended.json", encoding="utf-8") as file:
    for name, run in json.load(file)["runs"].items():
        print(name, run["post_event_peak_deg"], run["settling_s"], audit_run(run))
PY
```

The short `probe()` records 240 ticks per case, starting 100 μs before the
load edge. Its first angle, speed and acceleration match the reference.
Initialize id = 0, iq = (J·accel + B·ω + load)/(3 λ), and use the matching ρ
from Eq. 4. Set z = −ρ for CTA alone, or (z,h,r) = (0,ω,ρ) for the observers.
PI states (0, Rs iq + 2 ω (λ−λnom)) give the instantaneous feedforward balance.
This deliberate local initialization cannot predict the earlier transients.

The extended replay uses zero initial state throughout, simulating [0,10) s in
tests 1–2 and [0,19) s in tests 3–4. Primary runs `tN_cta`, `tN_standard` and
`tN_modified` follow Eqs. 8, 11–12 when applicable. The suffix `_fig2` switches
only the observer input, and `_period5` changes only the step reference in
modified tests 3–4. Graph edges follow each run's own `targets`. In CTA alone the
observer is bypassed and its inactive estimate columns are constant placeholders.
All rows refer to the start of tick k, including pre-update memory and the command
for [k,k+1). The load changes at the indicated tick. Columns use SI units.

Across 22 runs, all 65,600,000 ticks contribute to per-run SHA-256 over
row-major little-endian binary64 samples in the exact column order, without headers.
The saved numeric rows retain the 20 ms grid, the 240 event samples, the final
tick, peak and last exit/return witnesses. Replay is needed to regenerate omitted
rows. The post-load absolute angle error peak and first return that remains inside
±0.1° until the last tick are computed on the full 5 μs grid. Time to settle is
relative to the load edge, null if still outside at the last sample. The short
probe always leaves settling and differences from Tables 4–7 null. Ratings
are diagnostic only. Comparing dq magnitude with 4 A does not resolve RMS vs
peak, protection settings or overload capability.

The independent audit checks stationary flux balance using
Ψ = (0.05(id+j iq) + λ) exp(2jθ), dΨ/dt = U − 1.5 I, and rotor momentum balance
with trapezoidal residuals over contiguous 5 μs pairs. It also checks Eq. 4,
the signed-root current command, nominal PI voltage, its radial saturation,
stationary hold, the observer branch and memory updates against the recorded old
states, and confirms the saved peak and settling witnesses.
A 1e−5 absolute per-quantity SI residual budget is specific to these short
intervals. Missing intermediate rows cannot establish a global extremum by
inspection. Replay and verify the full-sample hashes in the same environment.
