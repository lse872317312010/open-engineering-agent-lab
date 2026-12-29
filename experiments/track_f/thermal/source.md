# Kirchgässner, Wallscheid & Böcker — thermal neural networks

**Question.** Can the normalized four-state temperature cell reproduce the rate balance of
a known OEAL network at the stated sample time? Can its sensor map be checked separately?

## Primary sources and binding

- [Engineering Applications of Artificial Intelligence 117, 105537](https://doi.org/10.1016/j.engappai.2022.105537)
  (2023), [final paper uploaded by O. Wallscheid](https://www.researchgate.net/publication/364994920_Thermal_neural_networks_lumped-parameter_thermal_modeling_with_state-space_machine_learning),
  pp. 4–7, Eqs. (8)–(9), §3, Tables 1–3. [Author preprint v2](https://arxiv.org/html/2103.16323v2)
  §§II–III corroborates the recurrence and scaling. Fold IDs come from the final §3.1.2.
- §3 uses an 8-pole-pair, 22/52 kW PMSM sampled at 2 Hz. Use signed mechanical rpm
  divided by 6000, equivalent to rad/s divided by 200π. Take Euclidean dq norms before
  dividing by 130 V and 100 A. Divide all Celsius readings by 100. At tick k, concatenate
  ambient and coolant, current estimated PM, stator yoke, tooth and winding, then voltage
  norm, current norm and mechanical speed, in that order. PM represents four sensors
  averaged over a single magnet. Torque and profile ID are excluded.
- Write T for the four normalized states followed by both boundaries. For each state i,
  accumulate hᵢ = πᵢ + Σⱼ≠ᵢ γᵢⱼ(Tⱼ − Tᵢ). Emit x[k] and update all four simultaneously
  to xᵢ[k+1] = xᵢ[k] + 0.5 × 10^θᵢ hᵢ. Reset per record. Each γ is reciprocal.
  Of 15 upper-triangle outputs, only 14 touch a state. The final ambient–coolant
  conductance has no effect. For Eq. (9), each layer applies σ(Wz+b), W output-major.
  The first W combines the blocks for state and observed inputs in the order above.
  π and γ are nonnegative. The learned parameters have no independently identified SI scale.
- The NumPy port adapts the MIT [author cell, lines 167–263](https://github.com/wkirgsn/thermal-nn/blob/62699bc99ce6a6a8170136e32f11a4a34f4503a4/aux/lptn_model.py#L167-L263)
  (see `AUTHOR-LICENSE.txt`). It retains upper-triangle indexing and pre-update readout.
  It follows the article's input order, scales and unclipped transition. Even the historical
  [data module](https://github.com/wkirgsn/thermal-nn/blob/62699bc99ce6a6a8170136e32f11a4a34f4503a4/aux/data.py#L272)
  divides currents by 200. The newer [demo](https://github.com/wkirgsn/thermal-nn/blob/531f2275adcbb9ad562dd59cb1c8043630ae0e11/TNN_tensorflow.ipynb)
  uses additional channels, temperature / 200, column maxima, exp(caps), clipping and
  different layer widths. Its saved model would need its own preprocessing and topology.
- Table 2 lists three activations per branch and two intermediate widths. Reading
  π as 9→109→3→4 and γ as 9→2→2→15 gives 1436 + 71 + 4 = 1511 trainable
  scalars with biases and θ. Table 3 lists 1525. No extra parameters are inferred.
  The smaller 64-parameter model's 3.18 K² MSE and 5.84 K maximum are literature
  values only. The [author confirms the repository supplies no pretrained model](https://github.com/wkirgsn/thermal-nn/issues/10#issuecomment-2479577130).

## Separate inputs and limits

[Electric Motor Temperature](https://doi.org/10.34740/KAGGLE/DSV/2161054), Kirchgässner,
Wallscheid & Böcker (2021), [version 3](https://www.kaggle.com/dsv/2161054). Optional local
checks read rounded numeric observations from the [first author's notebook](https://github.com/wkirgsn/diss-wk/blob/f70aa4a4c0a66a6aa828dff67760c54caa83aa60/notebooks/5.0-datasets_comp_diss_plots.ipynb),
zero-based cell 2, text output of the transposed dataset. Use displayed rows 0–9 and
1330806–1330815, omit torque and retain source precision. The [dataset catalogue](https://github.com/jonathanwvd/awesome-industrial-datasets/blob/master/markdown/electric_motor_temperature.md)
reports [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Retain these terms and
the attribution above for the excerpt and its normalized feature table. No dissertation code
is copied. These excerpts check feature scaling and the sign condition below. They do not verify the raw
dataset bytes or provide complete trajectories. Profile 17 is outside the listed holdouts
and 71 is in V1. Neither is in G. §3.1.2 swaps validation and test V1/V2, repeats
each fold with ten seeds and reserves G for generalization. A fit or paper score still
requires the complete measurement file, compatible model parameters and fold/seed provenance.

**Synthetic component experiment.** Reuse `oeal.refined_thermal.ThermalNetwork`,
`CAPACITIES`, and `LINKS` at OEAL `2afcdca77f75e93babd9d613a26ef5111f49a2e3`.
Source of initial temperatures, powers and duration is
`benchmarks/validate_open_models.py:146–156`. Native ZOH steps of 0.1 s are grouped
five per paper tick. Initialize the cell from native winding, core, junction and
board temperatures. Sample case and sink as boundaries at each cell tick. Both direct ambient links
terminate on these boundaries. This partition exercises the four-state interface
without identifying any OEAL state as a measured PMSM component. Supply θ = −log10 C,
γ = 1/R for each link, and π = P/100 with C in J/K, R in K/W, P in W. This special
case cancels the temperature normalization. The cell rolls its own states forward.
For a local rate check, evaluate native rates on those same states and the two sampled
boundaries. Original six-state native integration proceeds independently. No learned
weights, fitting, raw measured trajectory replay or hardware inference occur.

## Checks fixed before implementation

- First step from the independent SI heat balances must be (90+1/36, 80−8/21,
  62.5, 60+49/60) °C within 1e−11 K. All cell increments divided by 0.5 s must
  agree with the four projected native rates within 5e−11 K/s. Net power residual
  must be below 5e−10 W. The native 0.1 s × 5 and 0.5 s states must agree within 1e−9 K.
- Keep the continuous ZOH versus first-order cell gap visible. At the first junction
  update Δt/(RC) = 1.25, so expect a gap above 1 K. No claim of exact integration.
- Check all pair indices, equal-temperature equilibrium, reciprocity, ignored boundary
  link, signed speed, held-out IDs and state resets. Reject invalid shapes, nonfinite
  numbers, negative conductances/losses, mismatched timebase and missing weights.

## Additional predeclared check of initial-state sensitivity

§2 suggests initializing estimates at ambient, and §3.4 discusses a ±10 K error
band under detuning. Run a second cell from OEAL ambient (25 °C at each of the four
estimated nodes), with the same powers and native boundary samples. With frozen SI
coefficients the affine forcing cancels in the difference δ between this trajectory
and the nominal cell. Independently compute δ[k] = (I + 0.5 A)ᵏ δ[0] using powers
of the four-state principal submatrix A of the native continuous generator. Require
peak discrepancy below 1e−9 K over every step. Require spectral radius below one
for this discrete submatrix only. Count how many absolute differences exceed 10 K
at 100 s. This measures isolated sensitivity on this synthetic case. Neither the
reference trajectory nor the time horizon is that of the article's Fig. 12.
A state inside the band at the last sample has no implied settling-time guarantee.

## Independent source check and profile interface

To recheck the excerpt, download the **raw** historical Python cell file and the
first author's **raw** dissertation notebook from the pinned source URLs in
`input.json`. Retain the original bytes, including line endings. From the repository
root, run the following command with their local paths.

```sh
python -m experiments.track_f.thermal.check_sources lptn_model.py 5.0-datasets_comp_diss_plots.ipynb
```

The optional checker reads both files as data and compares SHA-256 values. It also
reconstructs the feature excerpt from the saved notebook output without executing the
notebook. Add `--sheng` to compare all six OLTEM fixture rows including torque.
The local input retains hashes and row indices only. Temporary observation-level CSVs
are discarded. Ordinary replay needs neither file.

For an independently verified compatible numeric checkpoint, call
`profile(initial_c, samples, trained_heads(checkpoint))` in `model.py` once per
complete record. The first W in each branch must be column-permuted into the article
ordering. Use `SENSOR_FIELDS` for the seven input columns and `TARGET_FIELDS` for the
initial state. The final output row is the terminal state after the last input.
Only the activation primitives and supplied-coefficient interface were exercised here.

## Post-hoc minimum-temperature sign check

Conditionally initialize all four states from each measured row, using the two
measured boundaries, a common positive temperature scale and nonnegative
thermal conductances, losses and inverse capacities. At a state colder than
every other node, every summand in Eq. (8) is nonnegative. Its very next
temperature cannot be lower. The same implication is checked over rationals
in TrackF.thermalMinimum for both papers. A negative increment is a witness
against exact one-step interpolation of that pair under these assumptions.

The two printed temperature formats are six fractional decimal places and six
places in scientific notation (10¹ °C here). Allow ±5 µK per temperature
as a conservative **display-rounding** assumption. In minimum.csv the compared
state is the coldest of the four at the old row, indexed from zero. Its
margin to the coldest of the other five nodes must be at least 10 µK.
For eligible rows record max(old − next − 10 µK, 0). Other rows carry zero
and an eligibility flag of zero. Columns ending in _uk are in microkelvin and
_microdegc are scaled Celsius readings. Never join profiles or skipped indices.

The stator tooth cooled beyond the rounding allowance on 6 of 9 eligible pairs from 18 adjacent pairs.
For example, rows 1→2 of profile 17 give 18.294807→18.294094 °C.
This calculation uses the same source excerpt as the other thermal paper.
The observations overlap. It is **not** a held-out prediction, test of learned
weights, or claim that the change exceeds sensor noise. Filtered signals,
unobserved temperatures and recurrent estimates may differ from these inputs.
