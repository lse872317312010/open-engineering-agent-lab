# Wang et al. · Synthetic speed control with a native OEAL current loop

[Wang, Fang & Xu, Applied Sciences 15, 5476 (2025)](https://www.mdpi.com/2076-3417/15/10/5476)
· [DOI 10.3390/app15105476](https://doi.org/10.3390/app15105476)
· [Publisher PDF](https://mdpi-res.com/d_attachment/applsci/applsci-15-05476/article_deploy/applsci-15-05476-v2.pdf?version=1747217162)

**Scope.** These tests close an explicitly synthetic speed loop around OEAL's coupled
nine-state joint. The paper's vibration coefficients, gains, differentiator,
speed-loop timing, force conversion and authoritative Fig. 6 wiring remain unidentified.
Its raw data are by request. The simulations cannot establish the authors' robot
performance or select a scientifically validated controller.

## Replay on the pinned tree

Start at the OEAL root pinned to `1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f`.
Only this directory and the mainline OEAL tree are used. No older replay bundle,
Lean, network or Simulink is needed. The recorded environment was Python 3.12.14,
NumPy 2.2.6, SciPy 1.15.3 and jsonschema 4.26.0. Use a fresh OUT directory.

~~~sh
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:.:tests
W=benchmarks/track_e/swarm/wang/closed
OUT=wang-closed-results
python -m unittest discover -s "$W" -v
python "$W/run.py" --output "$OUT"
python "$W/run.py" --output "$OUT" --verify
~~~

`--verify` recomputes all trajectories, then checks the immutable ledger, views,
CSV bytes, summary and mainline Track E projection. `synthetic_pin` identifies the
new base, mainline input hashes and this extension. The original `provenance.base`
remains the earlier Track E transcription baseline. The runtime versions, code
hashes and canonical content participate in the ledger digest.

## Model and clocks

- Start at zero speed, angles, currents and controller states, with three temperatures
  at 25 °C. `wang_loop.py` uses native `coupled_rhs` and `rk4` at 5 µs. The PMSM,
  transmission error, flexible shaft, loads, friction, thermal and inverter models
  are OEAL fixtures. Table 1 provides ratio 81 and, conditionally, `Rs=0.25 Ω` and
  `Ld=Lq=4.9 mH`. The seven pole pairs and flux 0.03 Wb are synthetic. With equal
  inductances Eq. 23 gives `Kt=0.315 N·m/A`. The article's back-EMF and current
  conventions are insufficient to determine these values.
- The command steps at 5 ms from rest to **motor** 100 rpm (conditional reading of
  Fig. 7) or 1500 rpm (Table 1 stress scale). Use +0.1 N·m opposing output load from
  150 ms. The horizon is 300 ms. Each condition has a matched speed PI comparator.
  The source's robot trajectory and 50 mm/s task do not enter these tests.
- `capture` samples both mechanical angles at the same 1 ms frame boundary. This
  interval comes from Section 3.1.1's Fig. 5 acquisition. Treat both channels as unwrapped
  20-bit, aligned nearest codes with ties to even. Assume common 40 µs transport
  (Section 3.2.2) and first publication at the next 50 µs current tick. Use stationary
  prehistory. The actual frame indices are verified against raw native states.
- With Eq. 14 error `e=θm−81θr` and backward differences at 1 ms, take
  `f=0.1 Δ²e/H²+2 Δe/H` in rad/s². The dimensionless 0.1 and 2 s⁻¹ lump the Eq. 19
  force-to-acceleration conversion. The plant evolves physically through torque.
  No extra force is injected. This sampled signal avoids the simultaneous
  acceleration loop of the earlier ideal-torque diagnostic.
- `request` reads the pre-update TD, ESO and PI memory. `regulator_rhs` and `update`
  advance the controller over the next 1 ms using two native 0.5 ms RK4 steps.
  Hold the delivered angle, vibration term, target and accepted torque command.
  The TD is a critically damped filter with repeated pole −60 s⁻¹ and output
  `w,a=dw/dt`. Its synthetic rate comes from the observer gain polynomial.
  The speed PI uses `20(w−ωfeedback)+100 I`. The observer gains are 180, 10800,
  216000 in successive inverse powers of seconds and `b0=1/Jm=500` in angular
  acceleration per N·m. These synthetic gains and the force map reuse
  `benchmarks/track_e/round2_diagnostics.py`.
- `CurrentLoop.step` supplies `Treq/Kt` to the native current PI with zero d request.
  Direct rotor commutation and ideal dq currents isolate the slower measurement path.
  The 15 A reference radius, 48 V bus with a `48/√3` V vector radius, native PI
  back-calculation and one 50 µs stationary-vector delay are active. The speed PI
  memory freezes on current reference clipping when its error would increase the
  excess. Voltage clipping alone does not freeze this outer memory. The observer's
  drive uses `b0 Kt iq_ref` **after** reference clipping. The actual torque is
  `Kt iq` and can differ during transients and saturation. A reference cap cannot
  guarantee a physical current bound. No hardware safety conclusion follows.

## Feedback variants

Let `p=σ(z1−θm)`, `u=b0 Taccepted` and
`ż=(z2, z3+v+u, 0)−βp`. The speed feedback is z2 except in the PI comparator,
which uses the latest 1 ms motor secant. With `P` the speed PI contribution,
`b0 Treq=P+s(a−F−f)`. The printed Eq. 35 corresponds to `s=−1`.
All variants share the same current actuator, inputs, TD and clocks.

| Name | σ | v in observer | F in command | s | Interpretation |
|---|---:|---|---|---:|---|
| pi | — | bypass | bypass | 0 | Matched speed PI and native current loop |
| oracle | +1 | d | d | −1 | Printed Eqs. 28 and 35 supplied a simulated residual |
| printed | +1 | z3 | z3 | −1 | Replace the unknown explicit input by its estimate |
| feed | +1 | f | z3 | −1 | Fig. 6 disturbance input with Eq. 28 innovation |
| fig6 | −1 | f | z3 | −1 | Also reverse innovation as drawn |
| compatible | +1 | f | z3 | +1 | Opposite command compensation as a comparison |

The oracle uses `d=am−b0 Te_actual−f` from the true plant at capture, available to
that variant only. All other ADRC traces record it for diagnosis. It requires
unavailable internal information. Reading Fig. 6 as state evolution requires
treating its derivative-labelled blocks as integrators and its torque scaling as
Eq. 35. The alternate signs are hypotheses, with no claim to the authors' firmware.

## Evidence and interpretation

`summary.json` gives per-case metrics and matched common-prefix comparisons.
`wang/result.json` includes formula settings, input fingerprints, all stream units,
native graph projections, and `scenarios[name].view` with individual signal epochs.
`wang/{name}.csv` contains actual speed-loop reads at 50 µs plus multiples of 1 ms.
`wang/{name}_inner.csv` contains every current PI tick, pre-step nine-state vector,
new q reference and limiter flags, and the previous stationary voltage on the
following interval. Each trace uses a right-open horizon. The post-step state is
`scenarios[name].terminal`. `ledger/` holds the complete canonical record.

The main RMS speed error compares filtered TD speed with true motor speed at
publication. Command-step RMS is reported separately. The diagnostic stops after
the first PI tick for which `|z2−ωm|` exceeds the synthetic 1500 rpm speed-error
guard. This monitor is external to feedback. Compare a stopped run only over
its recorded prefix. A completed run with any reference or voltage clipping
is classified as saturated.

Independent checks include equality to all 601 public `run_joint` baseline states
in the 30 ms current-step fixture, exact sensor indices, true torque balance,
closed-form TD step response, and per-update comparison to a held-input matrix
exponential. SciPy serves only as a controller reference. Tests perturb stamps,
torque acceptance and applied signals. Alternative poles or gains, force mappings
and discretizations can change the measured outcomes.


## Two independent scales

At the first nonzero command (6.05 ms), zero plant motion and PI memory at TD
startup make the signs directly checkable. For elapsed time t=1 ms, target Ω and
λ=60 s⁻¹, the continuous TD gives
`w=Ω[1−(1+λt)exp(−λt)]` and `a=Ωλ²t exp(−λt)`.
Integrating w gives `I=Ω[t−2/λ+(t+2/λ)exp(−λt)]`. At 100 rpm,
`P/b0≈0.000726` N·m. The literal command gives `(P−a)/b0≈−0.07028` N·m and
the alternative gives `(P+a)/b0≈+0.07173` N·m. This is a predicted sign
difference before any encoder or load disturbance.

The synthetic motor's steady Eq. 22 q voltage at zero d current and nonnegative
motoring q current satisfies `vq ≥ nₚψ Ω`. At 100 and 1500 rpm the lower bounds
are 2.20 V and 32.99 V. The 27.71 V vector cap corresponds to about 1260 rpm
at zero current. Thus 1500 rpm exercises a voltage-limited operating region
under this convention. This check excludes field weakening and makes no claim
about the published robot. The 15 A q reference limit allows 4.725 N·m using
the synthetic torque constant. No Table 1 hardware rating is imposed as a trip.
