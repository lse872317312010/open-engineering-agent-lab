# Sheng et al. (2025), OLTEM

[Publisher text, equations, Tables 1–3](https://www.mdpi.com/2673-2688/6/8/173),
DOI [10.3390/ai6080173](https://doi.org/10.3390/ai6080173), AI 6(8), 173,
CC BY 4.0. This is an independent component study. No author checkpoint, complete
training run, or measured OLTEM predictions were available here.

## Contract from the paper

- §2.2 Eq. (2), §3.2 Eq. (4), §3.5 [Fig. 10](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g010.png).
  At sample k, let z = [T, B] contain four previous estimates (PM, stator yoke,
  tooth, winding) and two observed boundary temperatures (ambient, coolant).
  For each state, use
  **T′ᵢ = Tᵢ + Ts κᵢ [πᵢ + Σⱼ γᵢⱼ (zⱼ − Tᵢ)]**.
  The last two columns resolve the auxiliary sum in Eq. (4) using Eq. (2)'s
  separate boundary count. Exchange is positive inward, self-links zero.
  In physical units, Ts is s, π is W, κ = 1/C is K/J and γ = 1/R is W/K.
  These dimensions follow Eq. (2). The abbreviations print incompatible powers
  of W and K and call the estimate normalized. Under a shared transformation
  (T − offset)/scale, both boundaries transform too, and π scales by 1/scale
  with γ,κ fixed. The authors' actual normalization is unknown.
- Eq. (5) and §§3.3–3.5, [Fig. 8](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g008.png).
  Average H×W per channel, concatenate the four current state values, excite
  via the caller's network and multiply the original channels by its weights.
  Both conductance and loss use SC-SE. The conductance projections, excitation
  MLPs and κ mapping require external functions. §3.2 describes baseline
  κ constants, whereas §3.5 describes an OLTEM MLP.
- [Fig. 9](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g009.png)
  specifies loss dimensions (13+4)→128→128→64→8, LeakyReLU after the first
  three affine maps, SC-SE, dropout 0.5 (identity for inference), 8→4, ReLU.
  Table 1 gives a slope of 0.2104 and a conflicting hidden width of 112,
  RMSprop at 0.001937 and validation MSE 1.39 °C². The adapter checks the
  diagram widths only. It never initializes weights.
- §§3.5, 4.1, Table 2, [Fig. 15](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g015.png).
  Eight measured inputs plus i_s = hypot(i_d,i_q) and u_s = hypot(u_d,u_q)
  give ten observable features. The adapter refuses to silently construct
  the other three. Profile identifiers and target temperatures are excluded.
  §3.5 gives an 8:2 profile split and three generalization profiles but no IDs,
  complete preprocessing, initialization, or dynamic load factor formula.

## Independent inputs and checks fixed before implementation

The [dataset](https://doi.org/10.34740/KAGGLE/DSV/2161054) is attributed to
W. Kirchgässner, O. Wallscheid and J. Böcker. The optional local checker uses six rounded measurement
rows for feature, descriptor and sign checks. The input retains indices and a checksum
only. Temporary rows are discarded and only aggregates returned. See the [author notebook](https://github.com/wkirgsn/diss-wk/blob/f70aa4a4c0a66a6aa828dff67760c54caa83aa60/notebooks/5.0-datasets_comp_diss_plots.ipynb),
cell index 2, output 0, blob 4b9f3eb2ba92bb36b91028bca45cd93c080028ca.
[Loader](https://github.com/wkirgsn/diss-wk/blob/f70aa4a4c0a66a6aa828dff67760c54caa83aa60/src/mawkutils/data.py)
and [author description](https://arxiv.org/html/2103.16323) support
measures_v2.csv and 2 Hz. Use 0.5 s for the fixture, with no claim about
Sheng's resampling. No transition joins profiles 17 and 71. No external
program code is copied. Compare each magnitude to √(2/3) times the vector
norm from OEAL inverse Clarke in a zero-angle test basis (1e−12 A or V).

For a weight-independent Fig. 8 comparison, freeze each earlier row's
observable current and voltage magnitudes as a 1×1×2 input probe and swap
only the four temperature entries between adjacent observations in the
same profile. These measured values serve as diagnostic inputs, outside
any prediction. The SE descriptor must remain identical while the SC-SE
suffix must retain each nonzero temperature change (norm error ≤1e−12 K).
Only the suffix enters this norm. No currents, voltages and temperatures
are summed together. The direct state path can distinguish these inputs.
An excitation that ignores its extra coordinates gives a counterexample
to any inference that the gate output must change.

For Eq. (4), use OEAL refined_thermal.ThermalNetwork, its capacities and
links, and states and power vectors from tests/test_refined_thermal.py.
This synthetic check retains the native winding, core, junction, board
states and samples case and sink as boundaries. No component is identified
with a Paderborn part. Compare one-step increments with native rates to
1e−11 K, and heat balance against external flow plus active input to 1e−10 W.
A separate hand calculation at k=0 gives increments [1/36, −8/21, −47.5,
49/60] K. Also roll estimates forward on sampled boundaries and compare
against the native six-node exact held-power advance. The discretizations
must visibly differ (>1 K initially for the 0.5 J/K junction). Eqs. (3)
and (6) score this fixture only. Test SC-SE with analytic channel selectors
and invalidate bad dimensions, nonfinite inputs and nonphysical coefficients.

To diagnose the initial junction discrepancy, subdivide the first 0.5 s
with fixed power and sample case and sink from the native network at each
substep. Halving the final step from 0.5/64 to 0.5/128 s should reduce the
first local error by a factor in [3.8, 4.2] and the fixed-horizon maximum
state error by [1.9, 2.1], consistent with Taylor orders two and one. The
native held-power endpoint should be invariant within 1e−10 K. These
are numerical checks on this RC fixture, with no fit to Sheng's metrics.

[Fig. 12](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g012.png)
and §4.3 disagree with Table 3 on all four OLTEM MSEs and all four maxima.
Both transcriptions are in input.json, separately from computed evidence.
Neither is an acceptance target without the exact splits, weights and outputs.

As a separate publication audit, subtract full-model rows from the two
ablated rows of Table 3 at printed precision. Expect positive MSE differences
for all four components, but negative Max.Abs differences for yoke, tooth
and winding. These are contrasts of reported aggregate values. There is
no retraining, inference on held-out profiles, or significance test here.

The rounded measurement excerpt and its feature transformations retain the
[dataset terms](https://creativecommons.org/licenses/by-sa/4.0/) with the
attribution above. The companion checker in `../thermal/check_sources.py` with
`--sheng` tests these six full rows against the notebook's saved text output.

## Post-hoc minimum-temperature sign check

Conditionally initialize all four states from each measured row, using the two
measured boundaries, a common positive temperature scale and nonnegative
thermal conductances, losses and inverse capacities. At a state colder than
every other node, every summand in Eq. (4) is nonnegative. Its very next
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

The stator tooth cooled beyond the rounding allowance on 1 of 2 eligible pairs from 4 adjacent pairs.
For example, rows 1→2 of profile 17 give 18.294807→18.294094 °C.
This calculation uses the same source excerpt as the other thermal paper.
The observations overlap. It is **not** a held-out prediction, test of learned
weights, or claim that the change exceeds sensor noise. Filtered signals,
unobserved temperatures and recurrent estimates may differ from these inputs.
