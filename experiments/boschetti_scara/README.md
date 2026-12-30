# SCARA 550 | transmission, friction and holding effort

Source and credit are in [source.md](source.md). The [paper](https://doi.org/10.1007/s10846-025-02303-7)
is by Giovanni Boschetti and Teresa Sinico, 2025. This is an independent
mechanics benchmark using the published numbers. No new plant, solver,
controller, online connection or author archive is needed. OEAL's compliant
single joint and UR5e load do not describe this two-input mechanism.

## Run offline

Use an OEAL Git checkout with its base dependencies. Run from the repo root.
The reference checkout was `83b1d5979d25245c1b502a1c8b1b190599795238`.
The output parent must exist. Choose a fresh output name.

```sh
PYTHONPATH=src:. python -m experiments.boschetti_scara result
PYTHONPATH=src:. python -m experiments.boschetti_scara result --verify
PYTHONPATH=src:. python -m unittest discover -s tests -p test_boschetti_scara.py -v
# Optional algebra checks with Lean 4.29.0 and Std
lean experiments/boschetti_scara/Work.lean
```

Open `result/index.html` offline. The overview, equations and downloadable
traces read the same evidence. `--verify` regenerates in a scratch directory
and checks the complete inventory and every byte, including the ledger and
HTML. Use the same runtime for byte verification. Python, NumPy, checkout
and implementation fingerprints are part of the record. A new checkout
records its own producer and whether the nine directly bound OEAL files
match the reference. Replaying a reference-base record requires the exact
reviewed dependency fingerprint. Hashes do not authenticate a hostile host.

The existing `benchmarks.paper_replay_evidence` runs both conventions through
`paper-ingest`, `generate-algorithm` and `run-algorithm`. It archives SI
columns through `oeal.studies` and publishes the model view and content-addressed
ledger. Each run directory includes the exact inputs, compiled equations,
native raw trace, receipt and SI reference. The 1 ms compiler index orders
independent probes. The auxiliary streams use the OEAL solver-sample category
for algebraic evaluations. Their first column is a physical input, never time.
The nonlinear functions run in the host because the scalar compiler has no
exponential, sign or piecewise operator. Both friction placements use its
compiled two-port for the kinematics and the effort transform.

## Component API

```python
from experiments.boschetti_scara.model import Transmission, coupled_friction, friction, holding

port = Transmission("reciprocal")
ideal = port.evaluate(-0.375, 12.5, -12.0166, 0.0)
drag = coupled_friction(-0.375, 12.5, coordinate="nut")
angular_nm = friction(3, 0.25)
motor_hold_nm = holding(2.24)
```

- Motor rates are rad/s. Inputs F (N down) and T (Nm spin) are required
  efforts. For h=0.020/(2π) m/rad the compiled pair is L=hF (Nm),
  u=ż/h (rad/s). Physical linear speed is h u. The two gear factors b
  are either printed n or candidate 1/n. The map G from motor to joint
  speeds is [[h b3, h b4],[0, b4]]. Power duality requires Gᵀ times
  [F,T], including the reaction h b4 F on motor 4. No efficiency enters G.
- Eq. 41 at −0.0255 Nm implies −5.340708 N for the printed map and
  −12.016592 N for the reciprocal candidate. Only the latter matches
  Eqs. 42–43 to half a printed last digit. This constrains b3 alone.
  Both ideal branches preserve power. Dropping the cross reaction fails.
  Mapping J by G⁻ᵀ J G⁻¹ gives 1.399016 kg and −0.00445321 kg m in the
  candidate axial and mixed entries. Table 6's 0.000014 corresponds to
  a rounded angular J3 n3². Adding it directly as kg is unjustified.
- Eq. 45 uses signed angular speed for every row, including axis 3.
  Reported angular units do not establish how the PLC encoded the prismatic
  coordinate. Under the reciprocal hypothesis choose either the nut rate a
  or u=a+r with r the spin rate. The nut case feeds [f3,f4−f3] to the reduced
  port. The axial case feeds [f3,f4]. Pure spin separates their motor 3
  torques. Pure translation separates their stationary motor 4 reactions.
  A one-ulp change or reassociation near u=0 can switch the sign branch.
  No invented dead band, stick dynamics or smoothing is introduced.
- Table 3 is dissipative as a required effort. For 0<x=|v|≤d=φ12,
  φ4+φ5 x+φ6 x² ≥ φ4+φ5 d > 0 by exact decimal fractions. The logistic
  difference and Stribeck magnitude are positive there. Both tails also
  have positive magnitude. Yet the zero-speed jump is 2φ7−φ1 and the
  printed intercepts produce additional jumps just beyond ±d. Equality
  belongs to the core. Adjacent binary64 values are in each curve CSV.
- `optimized_probe` reads Table 7 as Eq. 44 only. Its missing φ10–12
  prevent a Table 7 Eq. 45. The low-speed probes retain negative v f(v)
  on axes 1, 2 and 4. The plotted probes span ±0.000125 rad/s.
  The positive-side sign changes are bracketed near
  7.91e−5, 9.32e−5 and 9.18e−5 rad/s. These are mathematical consequences
  of printed parameters, without evidence about the actual drive firmware.
- `holding` is restricted to 0, 2.24 and 3.32 kg. Never combine its empirical
  offsets with an already reflected gravity load. The incremental efficiency
  mean 0.823366 differs from 0.8237. With masses fixed and torque differences
  rounded by ±0.00005 Nm, the interval [0.822255,0.824479] includes 0.8237.
  Applying these static offsets as moving friction gives opposite signs of
  work under reversed pure spin. No bidirectional loss law follows.

## References, raw points and limits

The 48-digit Decimal reference evaluates both logistics and the two
outer branches directly. The host uses math.fsum for its three terms
to avoid the Python-version difference in built-in summation.
SI matrix checks cover every native output and
test omitted coupling. The independent comparisons use 5e−14 absolute
and relative tolerances. Lean checks ideal polynomial identities and a
conditional bound. It does not prove the transcription, transcendental
functions, numerical rounding or hardware performance.

`figures.json` records colour samples from the two 1191×1582 publisher PDF
page renders whose SHA-256s are stored there. Each grid is [x origin,
half span px, speed span deg/s on one side, y origin, px/Nm]. Panels 0–3
are Fig. 7 wide, 4–7 enlarged, 8–9 Fig. 8 axes 3 and 4. Each pick is
[panel, deg/s, RGB channel index, x pixel, min y, max y, median y, count].
Read three columns at x±1 px with a colour dominance threshold of 128,
excluding top-left legends. Independent review can use the optional
raster extraction script in the delivery bundle. No figures are fitted.
The 62 Fig. 7 readings combine blue markers and line. Dividing torque
by n gives smaller mean absolute deviations than either leaving it
unscaled or also dividing speed by n. Pixel estimates do not resolve
raw measurements. Among 48 Fig. 8 readings, all eight fourth-axis
second increments are negative, consistent in sign with Eq. 49 and in
conflict with the printed positive second increment. Overlapping marks
limit precision, especially on that axis.

The Appendix A witnesses compare separate unit accelerations and a
negative unit rate at q2=π/2, plus a static gravity check. A16 versus
A26/A32, A18 versus A27/A29, A11 versus A25 and A30 versus Eq. 34
need reconciliation. At 1 kHz the printed 5 kHz digital cutoff is
unusable. The thermal law, actual channel conventions, processing chain
and closed-loop trajectory evidence remain unknown. The
[author repository](https://github.com/TS-Robotics/SCARA-robot-parameter-identification-data)
had no confirmed dataset license at the reviewed revision. No LFS
payload was retrieved. Scientific acceptance remains unevaluated.
