# Thermal neural networks, a check of model size and pruning

Kirchgässner, Wallscheid and Böcker, [doi:10.1016/j.engappai.2022.105537](https://doi.org/10.1016/j.engappai.2022.105537).
The [published manuscript uploaded by a coauthor](https://www.researchgate.net/publication/364994920_Thermal_neural_networks_lumped-parameter_thermal_modeling_with_state-space_machine_learning)
gives Eqs. (8)–(9), Tables 2–3 and §§3.2–3.3. Both [v1](https://arxiv.org/pdf/2103.16323v1#page=7)
and [v2](https://arxiv.org/pdf/2103.16323v2#page=7) list the same hidden widths and model sizes.
The FLOP counts here come from the published Table 3. The [v2 figures](https://arxiv.org/pdf/2103.16323v2#page=8)
are an additional observation of the plotted experiments.

## What follows from the dimensions

Use nine inputs (four recurrent temperatures, two boundaries and three other observations),
separate loss and conductance heads, four scalar log inverse capacities, and affine maps
with biases. Count a map from a to b as (a + 1)b parameters. Take L in Eq. (9) to
include the output map. This agrees with the three activations and two intermediate
widths in Table 2 even though the row for L uses the word “hidden”. Use 1–3 maps per
head, with positive hidden widths. Dedicated loss branches are off.

* The 2021 and 2022 author demos each save three summaries of **297** trainable
  parameters. The 2022 [config](https://github.com/wkirgsn/thermal-nn/blob/62699bc99ce6a6a8170136e32f11a4a34f4503a4/aux/config.py#L69-L76)
  and [cell](https://github.com/wkirgsn/thermal-nn/blob/62699bc99ce6a6a8170136e32f11a4a34f4503a4/aux/lptn_model.py#L185-L308)
  give 9→16→4 and 9→2→15, hence 228 + 65 + 4 = 297.
  See cells 5, 7 and 11 of the [first notebook](https://github.com/wkirgsn/thermal-nn/blob/f9a1441d12a439c2a1e57fe298859bb4d4142513/ThermalNeuralNetworks.ipynb)
  and the [2022 notebook](https://github.com/wkirgsn/thermal-nn/blob/62699bc99ce6a6a8170136e32f11a4a34f4503a4/ThermalNeuralNetworks_tf2.ipynb).
  All cell numbers here are zero-based. The demos use other widths and preprocessing.
* For Table 2 the loss head 9→109→3→4 costs 1,436. The conductance head
  9→2→2→g costs 26 + 3g. With capacities the total is **1,466 + 3g**.
  Reaching 1,525 would require 3g = 59. No integer output count alone can do it.
  The 15 upper-triangle outputs in Eq. (8)'s network definition give 1,511.
  Excluding the unused ambient–coolant output gives 1,508.
* For one hidden unit per head the count is 32 + 2g. The 60 and 50 parameters
  in §3.3 imply 14 active outputs and nine after pruning. Figure 11 shows five
  dashed paths. The two notebooks' optional drop lists agree on all five plus
  ambient–coolant, which is absent from the figure. Their demonstration runs
  disable the optional mask. With two hidden units per head and g = 14, the
  count is 98, consistent with the approximate size mentioned in §3.2.
* For 64 parameters, the table below gives **all** compatible intermediate
  widths for the three conventions. A comma separates successive layers.

| Conductance outputs | Loss hidden widths | Conductance hidden widths |
|---:|:---|:---|
| 9 | 2 | 1 |
| 9 | 1, 3 | 1 |
| 14 | 1, 1 | 1, 1 |
| 15 | 1 | 1, 1 |
| 15 | 1, 1 | 1 |

The Python search covers widths 1 through 128, a superset of the exponential
grid in §3.2. `Algebra.lean` proves the count implications and classifications
for all positive widths in this interpretation, using Lean 4.29.0 and Std.
Widths in the Lean constructors are stored minus one. The proof does not
identify a trial, its activation functions, trained weights or scores.

In `architecture.csv`, case 0 denotes the demo, 1 Table 2, 2 the one-unit
minima and 3 the compatible 64-parameter shapes. Zero padding denotes an
absent layer. The last column estimates arithmetic cost under one explicit
convention. Count one multiplication and addition per kernel weight with
bias accumulation. For every directed exchange count a subtraction, product
and addition into the loss. Count two products and one addition per state
for the update, with inverse capacities precomputed. Ignore activations,
absolute value, indexing and clipping. This gives 2W + 3D + 12 operations
for W kernel weights and D directed exchanges, 20 before pruning and 12
after removing three internal and two boundary edges. The 15-output HPO
case gives 2,816, matching Table 3 under this convention. The compact
cases give 132, 136 or 148, leaving the published 149 unexplained.

## Figure 10 check

The [author raster](https://arxiv.org/html/2103.16323v2/pareto.png) is 1,000 × 537.
`input.json` preserves sufficient pixel sums, their source hash and notebook
observations. `check_sources.py` reproduces those sums from the original.
This is a retrospective digitization. Coordinates are zero-based with y down.
At row 452 and column 84 take darkness-weighted centers of the x and y ticks.
Fit x against log10(size) at 10², 10³ and 10⁴. Fit y against 2, 4, 6, 8 and
10 K². In six selected left-side column windows, sum positive green minus blue
and positive blue minus green separately across rows 26–329. Use the stronger
channel's weighted x centroid. This avoids the dashed Pareto lines.
`figure10.csv` records the raw color sums and inferred sizes.

The centroids round to **50, 64, 69 and 83** for pruned trials and **60, 74**
for unpruned trials. These agree with independently varying the two widths from
one to two in the single-hidden-layer model. In the window centered near 64,
green excess is 250,840 versus 147 blue. Under the added assumption of a
powers-of-two grid, the only pruned candidate has loss 9→2→4 and conductance
9→1→9. The paper describes exponential spacing without giving the full grid.
Overplotting and the lack of trial IDs preclude tying a point uniquely to
Table 3. No trial has been selected for inference.

For the red HPO ring, take the centroid of the 344 pixels with x > 610,
y > 306, R − G > 90 and R − B > 80. It maps to about 1,525 and 2.87 K².
The x residuals are 0.033 px for 1,525 and 1.471 px for 1,511. One pixel
near the marker spans about ten parameters. The readback checks consistency
with the table, with a one-pixel and 0.03 K² tolerance. It cannot certify
the exact model size or resolve the discrepancy.

## Exchange probe with observed values

The first author's [dissertation notebook](https://github.com/wkirgsn/diss-wk/blob/f70aa4a4c0a66a6aa828dff67760c54caa83aa60/notebooks/7.1-diss_tnn_therm_props.ipynb)
cells 2–4, 6–8 and 10 give the active edge order and **14 median conductances**
from experiment 85223, seed 7. Cell 7 evaluates the head with recorded
temperatures across the dataset. Cell 8 takes that seed's output, excluding
the last boundary pair, and cell 10 reports marginal medians. The four cap
numbers in cell 5 are initialization settings, as shown in the author's
[topology](https://github.com/wkirgsn/diss-wk/blob/f70aa4a4c0a66a6aa828dff67760c54caa83aa60/src/mawkutils/topology.py#L243-L273).
No learned capacities or simultaneous head outputs can be recovered from
these summaries. This later experiment uses a different input set, split
and temperature scale. Figure 11 uses an ensemble with random inputs.

Freeze the 14 medians to test the exchange term on the 201 six-temperature
snapshots from the synthetic benchmark described below. Route PM, stator yoke,
tooth, winding, ambient and coolant to OEAL winding, core, junction, board,
case and sink by position. No physical equivalence between these nodes is
assumed. Use T = degrees Celsius / 200 per the [dissertation data module](https://github.com/wkirgsn/diss-wk/blob/f70aa4a4c0a66a6aa828dff67760c54caa83aa60/src/mawkutils/data.py#L486-L564).
For each edge ij add γᵢⱼ(Tⱼ − Tᵢ) at i and the negative at j. Repeat after
masking the five dashed links of Figure 11. The helper `expand_conductances`
inserts zeros **after** head activation by canonical edge name. Cross-check
against the existing [Eq. (8) cell](../../thermal/model.py), using zero
forcing and a unit multiplier solely to extract the linear exchange operator
from the increment divided by 0.5 s.

In `trace.csv`, all, pruned and removed refer to the four state ports before
masking, after masking and their difference. Each removed magnitude is bounded
by the six-temperature range times the sum of removed incident conductances.
The maximum absolute change is 0.083089 in normalized exchange units. The
maximum cell discrepancy and six-node balance residual are both below 5e−16
against a 1e−13 tolerance. No exchange value has an independently established
SI calibration. We do not integrate these medians or quantify the accuracy
cost of pruning. The following dynamic test uses the actual OEAL conductances.

## Raw epoch alignment at author commit 531f2275

Read the [PyTorch notebook](https://github.com/wkirgsn/thermal-nn/blob/531f2275adcbb9ad562dd59cb1c8043630ae0e11/TNN_pytorch.ipynb)
cells 5, 6, 8, 10 and 13. The input tensor is time-major. Each profile
initializes its state from its first target, emits the previous state and
advances with the current input. The first emitted estimate already contains
the first measurement. The final propagated hidden state has no later target.

In the [MATLAB script](https://github.com/wkirgsn/thermal-nn/blob/531f2275adcbb9ad562dd59cb1c8043630ae0e11/matlab/src/TNN_matlab.m#L94-L141),
lines 105 and 136 initialize training and test from the first target in a
tensor. The [helper](https://github.com/wkirgsn/thermal-nn/blob/531f2275adcbb9ad562dd59cb1c8043630ae0e11/matlab/src/helper/generate_tensor.m#L19-L22)
already pairs raw inputs 1 through N−1 with targets 2 through N. The
first target is therefore **raw row 2**. The default [optimized layer](https://github.com/wkirgsn/thermal-nn/blob/531f2275adcbb9ad562dd59cb1c8043630ae0e11/matlab/src/optimizedTNNLayer.m#L69-L72)
calls [the forward pass](https://github.com/wkirgsn/thermal-nn/blob/531f2275adcbb9ad562dd59cb1c8043630ae0e11/matlab/src/tnnWithBackward.m#L36-L59)
that updates, clips, then emits. The [alternate wrapper](https://github.com/wkirgsn/thermal-nn/blob/531f2275adcbb9ad562dd59cb1c8043630ae0e11/matlab/src/DiffEqLayer.m#L17-L28)
also emits the [updated state](https://github.com/wkirgsn/thermal-nn/blob/531f2275adcbb9ad562dd59cb1c8043630ae0e11/matlab/src/TNNCell.m#L67-L91).
The very first label is thus used to initialize the state for its own
prediction. This timing matters when comparing implementations.

For one-based raw rows, let uᵣ denote input and yᵣ target, F a single update.
`epochs.csv` records exact row pairings, including the PyTorch first row.
The strict variants are diagnostic controls defined here.

| Mode code | Initial state | First emitted state | Targets | Scale fit |
|---|---|---|---|---|
| 0 PyTorch demo | y₁ | y₁ | 1…N | All profiles |
| 1 MATLAB demo | y₂ | F(y₂,u₁) | 2…N | All profiles |
| 2 Strict measured | y₁ | F(y₁,u₁) | 2…N | Training profiles |
| 3 Strict blind | Ambient | F(ambient,u₁) | 2…N | Training profiles |

`alignment.rollout` handles a single unpadded record per call, resets the
seed, clips the updated normalized state to [−1,5] and rejects any target
array in blind mode. **Blind applies only to the four target seeds.** All
modes receive the same externally supplied case and sink temperatures
throughout the simulation, along with the same physical power inputs.
The sentinel seed_target_row = 0 means no measured target seed.
Readouts use double precision for diagnostics. No training, MATLAB or
Simulink execution, or neural-network checkpoint loading occurs.

Both demos divide temperatures by 200 and fit the maximum absolute value
of every other input column on the full table **before** tensorization.
Test profiles 60, 62 and 74 can therefore influence the scaler. Preserve
the given raw column order, omit targets and profile ID, keep torque,
then append the current and voltage norms formed **after** scaling each
dq component. These are different from the article's raw norms and fixed
physical divisors. `fit_scaler` requires explicit training profile IDs for
strict mode and rejects zero denominators. `demo_features` takes the six
non-temperature maxima in the order of their source columns.

## Native timing and scale controls

Use the [base study's native fixture](../../thermal/input.json), from
`benchmarks/validate_open_models.py` lines 146–156 at OEAL
`2afcdca77f75e93babd9d613a26ef5111f49a2e3`. Run the unmodified
`oeal.refined_thermal.ThermalNetwork` at 0.1 s for 100 s at the given
constant power. Save every fifth sample. Feed case and sink as sampled
boundaries and propagate the other four states in the existing Eq. (8)
cell with the native physical coefficients, θ = −log10 C, γ = 1/R and
π = P/200. The division by 200 cancels the scale in the physical balance.
The two demos' learned heads, exponential capacity parameterization and
training loops are outside the test. The paper and demos have no
identified mapping to this fixture.

`native_alignment.csv` ties `time_s` to the input raw row and its
pre-update output. `next_time_s` labels the next native state, the next
PyTorch pre-update readout and all three post-update results. Each row
includes all six native temperatures at both endpoints, the six applied
`power_*_w` values and `ambient_c`. Hold powers and ambient over that
interval. Only `native_case_c` and `native_sink_c` supply the boundary
temperatures for a state update. The `native_next_*` values describe the
resulting reference state. MATLAB initialization alone reads the four
target values at the second raw row. A common transition isolates the timing
difference. Across 200 intervals, the
PyTorch next pre-update and strict measured post-update readouts agree
exactly. Relative to strict measured initialization, MATLAB's shifted seed
changes the trajectory by up to 7.224965 K. Initializing all four states
at OEAL ambient (25 °C) gives a maximum difference of 64.861111 K.
These are differences **between synthetic trajectories**.

Check the first update of each distinct seed independently with the
native SI derivative on the initial boundaries. With fixed coefficients
and common forcing, a seed difference δ must also satisfy
δₖ = (I + 0.5 Aₛₛ)ᵏ δ₀, where Aₛₛ is the four-state principal submatrix
of the native generator. The maximum derivative-based update error is
1.43e−14 K and the maximum seed identity error is 2.85e−13 K or less,
below the 1e−11 K and 1e−9 K checks.

Independently exercise scaling using two **synthetic** thermal profiles.
ID 1 starts at ambient and is training. ID 0 starts at the benchmark
temperatures and is held out. In `scalers.csv` compute the native case
and sink heat rejection (T − Tₐ)/R in W using `AMBIENT_LINKS`. All-profile
maxima are 6.155 and 3.746 times their train-only counterparts. These
diagnostic channels are independent of the state updates. They are not
substituted for measured electrical inputs.

## Optional aggregate-only validation

`validate_observations(notebook: Path)` accepts a local copy of the
[author's profile display notebook](https://github.com/wkirgsn/diss-wk/blob/f70aa4a4c0a66a6aa828dff67760c54caa83aa60/notebooks/5.0-datasets_comp_diss_plots.ipynb).
It verifies notebook and cell-2 display hashes before interpreting the 20
rounded observations in memory. Only aggregates leave the function.
The two windows are in profiles 17 and 71, both outside the demo test set,
so training-only and all-profile maxima coincide for the demo split on
these windows. Excluding the article's V1, V2 and G removes profile 71.
Four out of six maxima then change. This latter split is a sensitivity
check. No full-dataset scale or held-out error follows from these windows.
The optional exchange result uses the recorded temperatures instead of
OEAL temperatures and still has no score or trained weights.

```sh
PYTHONPATH=src:. python -c 'from pathlib import Path; from experiments.track_f.followup.thermal.model import validate_observations; print(validate_observations(Path("5.0-datasets_comp_diss_plots.ipynb")))'
```

## Recheck

Use the raw bytes of each source in `input.json` under its listed local filename.
Download GitHub files from the specified commit using **Raw**. Keep the figures
and notebooks outside the patch. With NumPy and Pillow, the following command
checks all 17 hashes and recomputes notebook and pixel observations without
executing author code.

```sh
python experiments/track_f/followup/thermal/check_sources.py /path/to/raw-files
lean -DwarningAsError=true experiments/track_f/followup/thermal/Algebra.lean
```

The existing MIT [author license](../../thermal/AUTHOR-LICENSE.txt) accompanies
the base cell. See [MATLAB-LICENSE.txt](MATLAB-LICENSE.txt) for the MathWorks
BSD notice. Numbers from the dissertation notebook are attributed to
Wilhelm Kirchgässner, [GPL-3.0 repository](https://github.com/wkirgsn/diss-wk/blob/f70aa4a4c0a66a6aa828dff67760c54caa83aa60/LICENSE).
No dissertation code or figures are included. Credit for the optional sensor observations goes to Kirchgässner, Wallscheid and Böcker,
[Electric Motor Temperature](https://doi.org/10.34740/KAGGLE/DSV/2161054),
under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
The author [describes the repository as training code](https://github.com/wkirgsn/thermal-nn/issues/10#issuecomment-2479577130).
A score reproduction still needs the measured profiles, the original
checkpoint or training provenance, exact topology and fold/seed records.
