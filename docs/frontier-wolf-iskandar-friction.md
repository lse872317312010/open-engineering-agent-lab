# Wolf / Iskandar — motor friction and reducer temperature evidence

DOI: [10.1109/ICRA.2018.8460613](https://doi.org/10.1109/ICRA.2018.8460613).
Exact paper identity and public author version: [DLR publication entry](https://elib.dlr.de/120472/),
[8-page institutional PDF](https://elib.dlr.de/120472/1/dynamic_friction_model.pdf).
The equations and Table II were inspected from the online PDF, including page
images; original PDF bytes were not downloaded or hashed. Only a typed equation
anchor and factual scalar coefficients/visual intervals are included.

## Confirmed scope

Equation 7 combines a signed Gaussian Stribeck term with one of three velocity
strengthening terms from equations 9–11. The native OEAL arithmetic DAG
evaluates the combination, while the sign, exponential and fractional-power
features are explicit external arithmetic primitives (not supported by the
native expression compiler). Units are documented normalized numeric coordinates,
not asserted heterogeneous physical-unit inference.

Table II is specifically the ILM85 motor at 30 °C, **not** the CSD25 reducer.
The displayed directional parameter variation is not a confidence interval.
The eight manually inspected Figure 3 red-marker boxes are coarse display
observations. They do not represent raw samples, uncertainty of a calibrated
instrument or exact digitization. For each box we compare sampled central and
Cartesian endpoint parameter-corner ranges over 21 uniformly spaced velocity
points. These are sampled sensitivity ranges, not certified extrema.

The source MSE column is 1434, 81, 73, 54 and does not print units there. The
source reports Case 3 as improving its **dynamic** measured-velocity MSE.
Our static central intersections 5/8, 8/8, 4/8 (cases 1–3) differ and are not
an author-error finding. Corner intersections 5/8, 8/8, 8/8. Differences
are preserved: central coefficients are averaged across directions; display
boxes and curves do not give exact source records or an independently
replicated fit. Do not rank dynamic models using these boxes.

Equation 6's acceleration-correlation estimator is tested under a constructed
piecewise-linear velocity path. The source identified motor inertia and torque
constant are used as synthetic truth (not re-identified from original records).
Closed endpoint and memoryless friction return the specified inertia to numerical
precision. An open endpoint, acceleration-direction-dependent friction and
the manufacturer's alternative torque constant show different estimator biases.
The history witness is a defined synthetic perturbation, not actual LuGre data.

Equation 8 prints a signed Stribeck term in its denominator, producing a
negative relaxation rate at negative speed. The separately computed local
perturbation witness uses an assumed bristle stiffness and compares literal
signed and magnitude-only denominators. This is a mathematical discrepancy
under the stated sign convention, not proof of actual author implementation or
source error. Zero-speed literal denominator is undefined; no native dynamic
model admitted. The source does not give all micro-damping/stiffness parameters.

## CSD25 source display, explicitly separate

The reducer is 80:1 and the source reports 75 Nm rating. Figure 9 displays
motor-side friction measurements for seven temperatures, 24–50 °C, with
30 experiments per temperature and accepted temperature variation ±0.1 °C.
The source reports a 42% high-speed ratio near 275 rad/s. On the online
page image, nearby (not precisely same-velocity) measured markers at 24 °C
and 50 °C have broad displayed torque intervals [0.243,0.263] and
[0.103,0.113] Nm respectively. Their interval ratio [0.392,0.465] is compatible
with the reported ratio. This is display corroboration only; it is not a
new numerical measurement, exact point pair or uncertainty interval.
Figure 10 reports a separate 23-minute, approximately 100 rad/s holdout
with an approximately 18% drop across 10 °C. The reducer temperature model
uses seven fit curves and three-neuron hidden layer; exact curve fit
coefficients, NN weights, raw time histories and exact sampling are unavailable.
No use of motor parameter Table II as reducer parameters.

## Reproduce offline

```bash
PYTHONPATH=src:. python -m benchmarks.frontier_wolf_iskandar_friction --out /private/wolf.json
PYTHONPATH=src:. python -m benchmarks.frontier_wolf_iskandar_friction --out /private/wolf.json --verify-only
PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_frontier_wolf_iskandar_friction.py'
```

The run emits derived aggregate JSON exclusively; output creation is exclusive
and verify-only replays without overwriting. Canonical result SHA-256
`27c7be3a3f2fce8bbfc8772ae4802e55a4b801085eb828855e3e15dde152823d`.
The full scientific, native dynamic, author numerical and hardware gates remain
unaccepted. The mathematical scope is the static combination, correlation
products and sensitivity witnesses; it is not a full robot plant, neural
friction model or a reproduction of the instrument traces.
