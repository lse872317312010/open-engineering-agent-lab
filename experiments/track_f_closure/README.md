# Four Track F checks on OEAL 4189811326f10cad50785f13413a60c90e13894a

These are offline component tests. The four source transcriptions and fixtures in
`experiments/track_f` are unchanged. Source text, executable assumptions, numerical
checks, the original experiments and hardware qualification are separate records.
No profile is admitted to the closed loop. Nothing here trains a network.

## Energy and temperature observations

[Kirchgässner et al.](https://doi.org/10.1016/j.engappai.2022.105537), Eqs. (8)–(9),
[author §II–III](https://arxiv.org/html/2103.16323v2). Four temperatures, two boundaries,
0.5 s. The TNN port uses reciprocal nonnegative conductances, nonnegative losses and
positive capacity. In the SI control the state order is winding, core, junction, board,
and the two sampled boundaries are case and sink. These names refer only to OEAL's
research network. The measured order is PM, yoke, tooth, winding with ambient and
coolant. There is no map equating the two physical systems.

1. Start with the six native `sheng/input.json` holds and `oeal.refined_thermal` values.
   Add two controlled zero-power uniform starts, all six at the fixture board
   temperature or all at ambient. Only the latter is an equilibrium with the bath.
   Compute stored heat Cᵢ ΔTᵢ and integrate signed heat into each node over the hold.
   The producer uses eight-point Gauss integration of the native ZOH plant. The check
   uses 40 Taylor terms from the resistance list for both endpoint and mean. Retain
   the left sample flux defect, each internal exchange and total external balance.
   Edge heat is positive from source to sink, with sink −1 for ambient air.
   Check both the four-state boundary and the complete six-node system.
   Require endpoint agreement within 1e−9 K and energy closure within 2e−9 J.
2. For native transition Φ and power transition D over h, set the off-diagonal
   sampled conductance to Cᵢ Φᵢⱼ/h and effective power to Cᵢ (D P)ᵢ/h. Detailed
   balance follows by similarity of the generator to a symmetric matrix. Average
   opposite directions only for roundoff. The missing *third* bath contributes
   (1 − Σⱼ Φᵢⱼ)(Tₐ − Tᵢ) K. Use the prior four-state TNN step on normalized
   temperatures and powers divided by 100. Expose this signed correction separately.
   It needs the known six-node physics. From a uniform hot start all visible
   differences vanish and positive heating cannot produce any cooling. The native
   drop falsifies exact matching by the two-boundary positive Euler cell on that
   input. Doubling all C, G and effective P preserves predicted temperatures and
   doubles the energy scale. Temperature consistency alone cannot calibrate joules.
3. A separate measured-data check uses the cold *pair* yoke and tooth. Let both be
   at most as warm as every outside node. Reciprocal internal exchange cancels so
   Cᵧ ΔY + Cₜ ΔT ≥ 0. Select only rows where the coldest tooth warms and the yoke
   cools. For a ±δ measurement representation allowance the necessary Cₜ/Cᵧ is
   at least (−ΔY−2δ)/(ΔT+2δ). Choose the largest such ratio per block by integer
   comparison, first tie. For equal capacities this witness alone forces uniform
   trajectory error at least min((gap−2δ)/2, max(0,−ΔY−ΔT−4δ)/4).
   Gap means the left separation from the other four nodes. The proof either
   preserves the ordering or charges the error needed to reverse it. No bound on
   the true sensor uncertainty or a fitted capacity follows. When there is no
   candidate, use tick −1, numerator 0 and denominator 1 as sentinels.

[Sheng et al.](https://www.mdpi.com/2673-2688/6/8/173), Eq. (4), Fig. 10.
The corresponding inequality for directed conductances is weaker. With Ts κ Σγ ≤ 1
the update is a convex mixture plus nonnegative heating. The lower-envelope test
uses independent rows with arbitrary coefficients at each step. A cold minimum
can only increase unless a boundary is colder. Keep the unrestricted sign check,
a deliberately overshooting Euler pulse and reciprocal-capacity counterexamples
separate. Row-sum stability and a constant capacity across steps are extra
hypotheses, especially when κ comes from a state-dependent network.

The local loader validates either the author's
[printed notebook](https://github.com/wkirgsn/diss-wk/blob/f70aa4a4c0a66a6aa828dff67760c54caa83aa60/notebooks/5.0-datasets_comp_diss_plots.ipynb)
or the exact file in [the OEAL data contract](../../docs/paper-tnn-real-data.md).
The display comprises two independent ten-row pieces (profile 17 first ten,
profile 71 last ten). Their clocks reset at the piece start. Assume ±5 µK display
rounding only. For full data use validation 4 and test 60, 62, 74 from the prior
benchmark without fitting anything. The ratio check rounds to µK with ±1 µK
allowance on parsed CSV values. Other CSV temperature checks use binary64 values.
No source rows or executable notebook content are saved. The source is
Electric Motor Temperature, W. Kirchgässner, O. Wallscheid and J. Böcker (2021),
[DOI 10.34740/KAGGLE/DSV/2161054](https://doi.org/10.34740/KAGGLE/DSV/2161054).
Derived observation summaries retain [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
The [author startup helper](https://github.com/wkirgsn/thermal-nn/blob/531f2275adcbb9ad562dd59cb1c8043630ae0e11/matlab/src/helper/projectStartup.m#L19-L23)
names the archive and DOI. The [author response](https://github.com/wkirgsn/thermal-nn/issues/10#issuecomment-2479577130)
documents the absence of a released pretrained model there. Sheng's data statement
links the unversioned dataset on 2 November 2024. Neither the exact byte revision
nor the Sheng split can be inferred from that link.
In either observation mode, the first and last ten rows are projected to original row
index, profile ID, four states and two boundaries. Retain the display's six fractional
digits (fixed notation at the start and scientific at the end). Check the digest
against the printed data and report any difference separately from whole-file identity.
These two blocks never enter the full CSV validation or test metrics.
The [author loader](https://github.com/wkirgsn/diss-wk/blob/f70aa4a4c0a66a6aa828dff67760c54caa83aa60/src/mawkutils/data.py#L495-L562)
links KaggleDataSet to measures_v2.csv. Digest agreement checks only displayed precision.


## Zero-load recovery under a queued command

[Wróbel et al.](https://www.mdpi.com/1996-1073/18/23/6113), Eq. (1),
§6 and Table 3. Reuse the 0.203/0.203/0.0026 s stand, SI Mechanics integrator,
and the earlier OEAL delayed stress prefix. The limits of ±0.6 pu shaft torque
and ±0.8 pu speed are from `benchmarks/track_f_synthetic.py:select_move`. The
5 ms hold, discrete commands [−1, −0.5, 0, 0.5, 1] pu, history and candidate
tests are engineering choices. The published stand case specifies horizons
10/2 and observer a = 0.7 and p = 75 with different initial conditions.
At pre-decision k = 13, 14, 15 and the refusal at 18, enumerate up to eight
holds. Use zero, one or two locked commands (immediate, queued, retain issued).
No issued command exists at the refusal. Count only words safe from their start.
Stop a branch when no prefix is safe. A start outside the limits makes this
question infeasible, leaving possible later re-entry open.

For the symmetric undamped, unloaded model, ω² = 2/(T Tc). In coordinates
z = shaft + i(w₂−w₁)/(Tc ω), a hold rotates about u/2. Check the interior
shaft extremum as well as both endpoints. The speed bound covers all words.
When u stays zero the modulus R and mean speed are invariant. Use R ≤ 0.6
for a safe terminal coast and additionally R ≤ 0.3 as an engineering target.
The earliest qualifying word of minimum R is replayed in native mechanics
with ten RK4 substeps per hold, only up to the load change at k = 80. The
independent check uses augmented matrix exponentials, stationary angles
and an RK polynomial. Summed word counts include prefixes at each depth.

For the three delayed successes, use the prior stand lift on the last three
motor speeds and two applied inputs, and separately reconstruct backward.
For a fixed word and exact zero-load model, a speed reading error ≤ ε induces
at most gᵣ ε radial and gₘ ε mean error, by the eight box corners. These
errors rotate or stay constant. Divide the shaft and terminal slacks by gᵣ,
and speed slack by gₘ + Tc ω gᵣ/2. Subtract the numerical guard before
division. Round the minimum down to 1e−9 pu. This is a sufficient error budget
for the fixed input sequence, with no guarantee of identical selection under
noise. True-state errors are retrospective. The observer bank is OEAL's legacy
approximation. The paper's explicit partitions, exact observer weights and
synchronized stand logs have not been recovered.

The article reports a 36,000-pulse incremental encoder. For an engineering test
assume exactly 36,000 counts per revolution, fixed unknown offset φ ∈ [0,1)
and no missed counts or filtering. This does not identify encoder decoding or
the paper's velocity estimator. Use differences of floor(36,000 θ/(2π)+φ)
from the native motor positions on consecutive 5 ms windows. One count is
60/(36,000 × 1450 × 0.005) pu. Differencing estimates an interval mean:

    mean(w₁) = (w₁(0)+w₂(0))/2 + u h/(4T) + Tc (s(h)−s(0))/(2h)

Here s is shaft torque in pu. Integrating the twist and mean-speed equations
gives this identity under a known constant drive and zero load. Check the
average-speed reconstruction against the endpoint assumption and a separate
integrated observation map. Partition the common phase at all count changes.
Use left-closed, right-open intervals, whose lengths are not probabilities.
The fixed-word sufficient bound and an explicit reselection at each phase
answer different questions. For a failed selection (−1) the two true slacks
are masked by zero. Positive speed and shaft margins can coexist with a miss
of the stricter 0.3 pu target. This is an offline experiment on the model.

## Voltage feasibility away from a measured axis

[Yan et al.](https://www.mdpi.com/2079-9292/13/4/699), Eqs. (14)–(16),
§§4.1 and 4.3, Tables 1–2. Retain the positive q-axis fits and the identified
Ld at x = id = 0. The article treats Ld as constant in the MTPA region and
takes f(q) and g(q) independent of id. Interpreting its static surrogate
directly as a lossless dynamic flux field produces unequal cross derivatives
d and zero. Its oriented closed-loop work is kept as a negative control.
The article's static objective does not require such a two-dimensional field.

Both alternative coenergies share the axis flux and Jacobian. Per factor 1.5,
A = ∫q f(q) dq + x g(q) + Ld x²/2 and B = A + d q x³/(6 Ir²).
If the off-axis differential Jdd is fixed globally, B is excluded. Both are
engineering hypotheses. The rectangle in `magnet.py` lies inside each rated
circle and the observed positive-q range. A Gershgorin bound certifies positive
definiteness there. Traverse both ways, stopped and at rated speed. Each
straight edge takes 120 periods of 100 µs. Corners retain one-sided derivatives.
Test v = Ri + J di/dt + ωₑ(−λq,λd) and the OEAL circular limiter
‖v‖ ≤ Vdc/√3 before saturation. This is a sufficient all-angle circle,
not a necessary condition for arbitrary-angle ideal average two-level SVPWM.
For the latter, given the initial electrical angle convention θₑ(0)=0,
apply inverse Park and inverse Clarke to the unmodified request; free
common-mode translation makes it feasible exactly when
max(va,vb,vc)−min(va,vb,vc) ≤ Vdc. In the case 11/12 local witness,
both completions pass this ideal hexagon condition at the prescribed angle
even across the seven printed parameter intervals, despite opposed circular
limiter decisions. This does not establish whole-loop hexagon feasibility.
Native torque, back-EMF and SVPWM kernels are reused on the prescribed current
path. No claim is made that the requested currents were tracked.

The cubic edge voltages use a Bernstein bound, independently checked at
stationary points of squared voltage. Simpson 3/8 integrates the cubic power
terms exactly up to floating arithmetic. At motor 1, cases 11/12, edge 0
tick 120, additionally perturb seven printed parameters independently by
half the last displayed unit. A sign check on the affine voltage map locates
both norm extrema and an independent coenergy calculation checks all 128
corners per completion. This is a print-resolution sensitivity test only.
The data statement provides an on-request route to the measurements.
There is no off-axis measurement bundle or controller-timing trace here.

## Local replay

Use a full-history OEAL checkout including the reviewed commit above. Apply the
patch to a clean tree. No workflow or live service is required. Python 3.10+,
OEAL's normal dependencies and optional SciPy are needed. Paths below assume
the repository root and a fresh target directory for each generation.

```sh
export PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m experiments.track_f_closure outputs/f-native
python -m experiments.track_f_closure outputs/f-native --verify
BOOK=/local/path/5.0-datasets_comp_diss_plots.ipynb
python -m experiments.track_f_closure outputs/f-display --notebook "$BOOK"
python -m experiments.track_f_closure outputs/f-display --notebook "$BOOK" --audit
python -m experiments.track_f_closure outputs/f-display --notebook "$BOOK" --verify
python -m experiments.track_f_closure outputs/f-data --dataset /local/path/measures_v2.csv
python -m pytest -q experiments/track_f_closure tests/test_track_f_closure.py tests/test_f_tnn_real_data.py
ruff check experiments/track_f_closure tests/test_track_f_closure.py
lean experiments/track_f_closure/Balance.lean
```

Use `--doi` to select one of these four DOIs at generation and verification.
The observation source is optional, restricted to thermal studies and never
downloaded by the runner. A missing or changed source cannot silently select
another mode. Each result has a study descriptor, content-addressed ledger,
local HTML with a signal inspector and a JSON view. Numeric check outputs are
printed as JSON by each invocation. The SI projection includes only columns
recognized by OEAL. Custom columns and their units remain in the full CSV descriptor.

`--verify` regenerates from source and compares every file byte, including the
runtime version labels. For a different numerical stack, `--audit` reads the
archived CSVs, runs independent numerical checks, rebinds the file inventory,
views, ledger and producer environment, and reports its own runtime separately.
It does not certify byte-identical regeneration. Use the same observation mode
and input bytes. For authenticity also check the externally recorded ZIP or
manifest digest. A self-consistent unsigned directory alone does not authenticate
a producer. The optional Lean 4.29.0 file proves rational implications under
stated assumptions. No Lean claim covers floating computation or original data.
