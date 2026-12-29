# Sheng OLTEM figures and possible held-out profiles

[Sheng et al., AI 6 (2025) 173](https://www.mdpi.com/2673-2688/6/8/173),
[DOI 10.3390/ai6080173](https://doi.org/10.3390/ai6080173). The native drive
test is independent of the post hoc comparison of published charts. It reuses
the [existing operators](../../sheng/source.md) for the sampled thermal
recurrence (Eq. 4) and SC-SE descriptor. No learned weights are initialized.

## Synthetic native drive and heat windows

The independent entry point is `native_drive.run_native(root, output, config)`
with `config` equal to the `native` member of input.json. OEAL revision
`2afcdca77f75e93babd9d613a26ef5111f49a2e3` provides the unchanged
[native joint example](../../../../examples/studies/native_joint_v1.json).
The [study runner](../../../../src/oeal/studies.py) invokes the original
[nine-state joint](../../../../src/oeal/multiphysics.py), PI current control
and RK4 plant. The 5 A q-axis step at 5 ms has a one-tick command delay.
There are 400 control intervals of 50 µs with 5 µs integration steps. Its
own three thermal states affect the motor resistance. The additional six-node
and Eq. (4) comparisons read its losses in one direction only. They supply
no feedback to that motor and claim no mapping to Sheng's motor.

`native_control.csv` preserves the 401 original control samples including the
endpoint. The tests reconstruct and hash the original stream from these
columns. For I² = i_d² + i_q², independently check the driver loss channels
against 1.5 R(Tw) I² and 1.5 Rds I² + Esw fsw |I|. The driver reports
instantaneous power. Build a **sampled** ledger of trapezoids, storing both
cumulative energies in J. This excludes friction and has sampling error.
Cross-check each cumulative loss with C ΔT plus integrated outgoing heat
from the original thermal equations. For the winding, use (Tw − Tc)/Rwc.
For the board use (Tb − Tc)/Rbc + (Tb − Ta)/Rba. The largest mismatch is
2.3441 µJ. A 5 µJ regression allowance here is empirical, without a
continuous-time error guarantee.

[ThermalWindowClock](../../../../src/oeal/multirate.py) takes the ledger
every control tick. Its 2.5 ms windows cover 50 intervals each, ending at
ticks 50, 100, …, 400. Reference scales come from the native loss law at
the nominal current command and ambient temperature. The sink converts
factors back to W. A separate sum of endpoint-weighted powers checks each
window. Substituting only the final power changes the first powered window
by up to 4.324 W. Total sampled heat is 0.152409 J copper and 0.178374 J
device. These are the only two heat inputs to the comparison.

The native [six-node network](../../../../src/oeal/refined_thermal.py)
receives copper at winding and the inverter's conduction and switching loss
at junction. This deliberate translation of the driver's `board_loss_w`
follows the device location in [OEAL's energy backend](../../../../src/oeal/backends/energy.py).
No other node receives external heat. One native network holds each 2.5 ms
mean. A second holds the individual control-interval means to check
aggregation, with a peak temperature difference of 3.11 × 10⁻⁵ K. Its 401
points feed OEAL's [amplitude screen](../../../../src/oeal/thermal_observation.py).
No noise prior was supplied, so the status remains unknown.

For each `native.csv` window at `time_s`, sample the first network's case
and sink as boundaries. π = [copper, 0, device, 0] W is externally observed.
With κ and γ from native capacities and reciprocal resistances, advance
winding, core, junction and board through Eq. (4). Compare the local rate
from the same starting state against independently signed edge flows and
the native rate. Maximum Eq. (4) rate discrepancy was 7.04 × 10⁻¹³ K/s or
less. The rolling state feeds back its own estimate, reaching a maximum
gap of 0.001080 K against native held-power evolution. Temperatures
`native_*`, `eq4_*`, `cut_*` are right endpoints at `next_time_s`.
An input mean for the whole interval is available only when the window
closes. This retrospective comparison does not forecast future losses.

As a negative control, remove only the reciprocal junction–board path.
For Q = (Tj − Tb)/0.8 W with temperatures in °C, a matched local step
changes C ΔT/Δt by +Q at junction and −Q at board. Separate rollouts with
identical powers and externally sampled boundaries end 0.005146 K warmer
at junction and 0.0001029 K cooler at board after the cut. The exact
`reciprocalCut` theorem checks the local energy identity for rational
inverse-capacity pairs, without asserting a rollout bound. The SC-SE
descriptor pools a 50 × 1 × 2 diagnostic input of interval loss powers
and appends the four left-state estimates. The cut leaves the two pooled
components identical while changing the state suffix. The descriptor is
a port check only. No gate, 13-channel feature vector or output head is
inferred, and these numbers cannot establish paper accuracy.

## What the article resolves

[Figure 5](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g005.png)
supports **112** for the tuned scalar `ploss_hidden_dim` in Table 1. In its
second panel, the red star spans x = 412…416. The grid at 50 and 100 is at
308 and 394 px. The linear reading 50 + 50(x − 308)/(394 − 308) gives 111.63.
Moving the midpoint and both ticks independently by ±1 px yields 110.23–113.10.
The blue groups in `widths.csv` include centers near 32 and 48, below the
64–128 search range described in §3.1. These are readings from marks, without
a trial log. Section 3.1 says later runs use the optimum.
[Figure 9](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g009.png)
shows 17 → 128 → 128 → 64 → 8, attention, dropout and 8 → 4. It does not
say how the optimized scalar changes these layers. Keep both records.

[Figure 15](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g015.png)
and §3.5 identify the ten observable channels in the prior feature adapter,
including the two vector magnitudes. The four temperatures are a separate
state input in Fig. 9. Even with all 14 channels, three of the 17 inputs
remain unexplained. Table 2 names 12 quantities before the two magnitudes,
and §4.1 mentions 13 dataset columns. The split identifier offers no basis
for filling missing inputs. The availability statement names the Kaggle
dataset. No public OLTEM implementation, checkpoint or supplementary schema
was located in the sources reviewed.

## Candidate profile order from measured curves

[Sheng Fig. 12](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g012.png)
shows three segments. [Kirchgässner et al., Fig. 9, p. 8](https://arxiv.org/pdf/2103.16323#page=8)
suggested the comparison from the similarly placed temperature transients and
two separators. The numerical reference is the [TNN author's PyTorch notebook](https://github.com/wkirgsn/thermal-nn/blob/531f2275adcbb9ad562dd59cb1c8043630ae0e11/TNN_pytorch.ipynb),
zero-based cell 5 for profiles and cell 15 output 0 for the labeled plots.
Only the green measured curves enter the profile comparison. The notebook
predictions are never treated as Sheng's. No upstream code runs.

The ordering **60, 62, 74** has the lowest balanced absolute separation of
the six tested orders, 2.675 °C versus 12.772 °C for 74, 62, 60. The search
was restricted to the three profiles shown in the notebook. This is a
candidate association, with no evidence of the exact preprocessing, split,
initial states or run identity. Do not use the IDs as verified test labels.

- Pixel coordinates are zero-based from the upper left. `input.json` holds the
  manually read axes, separator and crop positions. Rectangles are half-open.
  For ticks [bottom, top, low, high], read
  T(y) = low + (bottom − y)(high − low)/(bottom − top).
  Panels 0…3 denote PM, yoke, tooth and winding. Segments 0…2 are left to right.
- `anchors.csv` contains median green pixel rows at 5%, 10%, …, 95% of
  each local span. Use windows of ±1.5% and require G − max(R,B) ≥ 12
  in 8-bit RGB after excluding labels. Retain an anchor only if Sheng's
  segment and **all three** notebook candidates have marks. Variant 0 has
  206 of 228 possible comparisons. Variants 1 and 2 use ±1%, threshold 8
  and ±2%, threshold 18, respectively. They give the same ordering at the top.
- For each permutation average the absolute temperature discrepancies over
  common anchors within each panel and segment, then equally over the 12
  groups. `orders.csv` includes all 18 scores. Holding the support and axes
  fixed, ±1.5 px movement per median changes each discrepancy by at most
  1.5 times the sum of the two °C/px scales. Averaging gives the same bound
  B = 1.131 °C for every order because each profile occurs once. The smallest
  runner-up gap minus 2B across variants is 7.531 °C. `Algebra.lean` proves the
  rational separation and ordering inequalities given their bounds. It does
  not certify the digitization, calibration, profile IDs or floating-point code.
- `spans.csv` compares the PM horizontal spans separately using each chart's
  ticks. Sheng's approximate spans are 14586, 25564 and 23759 axis units.
  The largest matched gap is 64.4 versus at least 1825.9 for any other pairing.
  These comparisons conditionally read one displayed unit per iteration.
  Raster endpoints do not give exact record counts or a verified sample clock.

## Measured versus predicted marks

`pairs.csv` stores the central green and blue row medians and the nearby red
row extrema in [Figure 13](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g013.png).
Use Fig. 12 green threshold 12 as above, blue B − G ≥ 10 and B − R ≥ 20.
Skip points within 3 px of segment boundaries. Both colors must occur in
three adjacent columns with at most 5 px vertical extent per color there,
4 px in the center and at least 2 px between the central color supports.
`trace.csv` gives the signed prediction minus measurement in K, its magnitude
and a sensitivity interval for moving each mark ±1.5 px with fixed axes.
The 145 pairs split **0, 134, 11** across the segments. Overlap hides much
of the curves and the filter selects slowly varying, visibly separated lines.
This selection cannot estimate Eq. (3) MSE or Eq. (6) maximum error.

Map the displayed abscissa using each panel's 0 and 60000 ticks and retain
the red squared-error range within ±2 px of the nearest Fig. 13 column.
The panel titles refer to test data while the caption and §4.3 also mention
training. Fig. 12 is described as generalization. Cross-figure registration
does not establish identical data. `peaks.csv` takes the square root of the
highest visible red mark per panel at R − max(G,B) > 25. The sensitivity
range uses thresholds 10, 25, 40 and a further ±2 px vertically. Missed
narrow spikes and compression remain possible. All sensitivity intervals here
are changes under named perturbations, without probabilistic coverage.

`labels.csv` compares printed numbers only. All 24 scores in
[Fig. 14](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g014.png),
[Fig. 16](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g016.png)
and [Fig. 17](https://mdpi-res.com/ai/ai-06-00173/article_deploy/html/images/ai-06-00173-g017.png)
match their Table 3 rows. All eight OLTEM entries in Fig. 12 differ. Fig. 14
CNN-RNN reports a smaller maximum than Fig. 12 for PM and tooth, contrary
to the across-the-board statement immediately before Fig. 14 in §4.3.

## Source check and rights

Run the ordinary replay offline with the checked-in numeric extracts. To verify
their source using Pillow and NumPy, supply matching publisher renderings and
the original pinned notebook to the optional checker. It verifies decoded RGB
hashes, recomputes Fig. 5 and 13 marks and compares both extracted CSVs byte
for byte. A changed publisher rendering can fail this strict check.

```sh
python -m experiments.track_f.followup.sheng.check_figures f5.png f12.png f13.png TNN_pytorch.ipynb
```

Digitized coordinates and transcribed labels adapt the cited charts by
Yuzhong Sheng et al. under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The comparison uses [Electric Motor Temperature](https://doi.org/10.34740/KAGGLE/DSV/2161054)
by W. Kirchgässner, O. Wallscheid and J. Böcker via the cited notebook.
Retain [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
for the derived measurement coordinates and comparisons. The original dataset
and checkpoints are absent from this follow-up.
