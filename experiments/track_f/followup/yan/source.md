# Yan et al. · What can the printed model explain?

[Mingyu Yan, Bisheng Wen, Qing Cui and Xiaoyan Peng, Electronics 13 (2024)
699](https://www.mdpi.com/2079-9292/13/4/699), DOI 10.3390/electronics13040699.
The coordinates here derive from Figures 10, 14, 15 and 16, © 2024 the authors,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The optional image
audit uses scaled publisher renderings. No instrument logs were available.

## What is fixed in scheme 1?

Sections 4.2 and 4.4 say the fixed parameters are estimated at zero d current.
That leaves the q current open. Use Eqs. (14)–(21), the printed coefficients
in Sections 4.1 and 4.3, identified Ld from Section 4.1 and Fig. 13c, and
Table 1 as a separate nominal case. [The first study](../../yan/source.md)
gives the parameters and Eq. (21) branch. The SHA-256 of its input file is
pinned here. All currents use phase peak amperes per Eq. (19).

Write I = Is, u = −id ≥ 0, q = iq ≥ 0, g(q) = d q + e and
f(q) = a q² + b q + c. For comparison at equal I, apply every command
to **one** Eq. (16) map per motor and Ld, with f and g both varying.
This common-map evaluation is a hypothesis. The source does not specify
its exact experimental calibration or the calculation behind the
Section 6 percentages. We test 100(T3/T1 − 1) at equal current.

| Motor | I range (A) | Map Ld (mH) | Same baseline Ld, gain ≤ | Other baseline Ld, gain ≤ | Section 6 |
|---|---|---|---|---|---|
| 1 | 9–12 | 26.24 | 1.647614% | 0.959285% | 2.1% |
| 1 | 9–12 | 24.1 | 1.765720% | 2.739180% | 2.1% |
| 2 | 3–4 | 32.9 | 0.426880% | 1.249079% | 3.2% |
| 2 | 3–4 | 38.1 | 0.389356% | 0.395497% | 3.2% |

These are **unconstrained static bounds**. They ignore speed, voltage
limits and losses. The polynomial extension covers q from zero to the
current rating. The overlapping markers in Figs. 4, 7 and 12 cover only
about 0.5–12 A and 1–3.5 A respectively. Motor 2 at 4 A relies on
extrapolation. At rated speed some Motor 1 commands need more voltage
than ideal linear SVPWM delivers. Neither the table nor the plot readings
establish an experimental gain.

For each row, scheme 1 uses either the map Ld or the other reported Ld,
called L1 below. Freeze f and g at **any common** q0 from 0 to the current
rating. Also include the Table 1 fixed pair and, on Motor 1, the pair
0.04715 H and 0.4214 Wb from Figs. 6 and 3 at q = 2 A. No arbitrary
independent changes of Lq and flux are assumed. Scheme 3 can use any
motoring angle on that current circle, so the bound requires no numerical
maximizer. For the mixed Motor 1 case, set I = q0 = 12 A, L1 = 26.24 mH
and map Ld = 24.1 mH. OEAL gives 19.081134 and 19.560161 N·m, a
2.510474% difference. This conditional counterexample explains why the
shared-Ld assumption matters. It does not identify a calibration.

## Continuous bound and independent check

For fixed parameters Eq. (20) gives ρ = (Lq − L1)/ψ = u/(q² − u²).
For a paired freeze, the numerator of ρ′ after multiplying by g² is
a q0 (2 e + d q0) + b e − d(c − L1), strictly negative for these fits.
Take the extreme ratios of both fit endpoints and the other fixed pairs.
For r = u/I the increasing function r/(1 − 2r²) equals Iρ on
0 ≤ r < 1/√2. Thus we can conservatively retain each angular cell intersecting
the possible Iρ interval. Equation (16) also shows that reflecting a positive
id to −id cannot lower torque since f(q) > Ld.

In each of 32 current bins let I = P/H run between its endpoints using
a nonnegative variable s. For bin i, P is the rating times
(96 + i) + (97 + i)s and H = 128(1+s). In angular cell k of 256,
t = K/J = [k + (k+1)z]/[256(1+z)] for z ≥ 0. The endpoints at infinity
are included by continuity. Define X = 2JK, Y = J² − K² and D = J² + K².
Then r = X/D and q/I = Y/D. This covers 0 ≤ t ≤ 1. Multiply
T/(1.5 p I) by H³D⁴ to obtain

    e H³ Y D³ + P H² [d Y² D² + (c − Ld) X Y D²]
      + b P² H X Y² D + a P³ X Y³.

For each power j of s, divide the z coefficients of this expression by
the corresponding strictly positive coefficients of D⁴. The ratio of the
polynomial to D⁴ is a weighted average of those ratios for z ≥ 0.
Take the maximum Uj over every cell and the minimum Lj over cells retained
for scheme 1. Each Lj is positive. At the **same s** the torque ratio is at
most Σ Uj sʲ / Σ Lj sʲ, bounded by the largest Uj/Lj. The common H³ cancels.
This gives a bound for a continuum of currents and baseline choices.

`bounds.csv` stores the cell and polynomial indices and the exact integer
numerator and denominator of Uj/Lj for every bin, j and choice of Ld and L1.
All indices start at zero. Python uses exact decimal fractions and integers,
then rounds the gain bound up to 0.000001 percentage point. Lean verifies
five rational identities in `Algebra.lean`. The interval coverage, inequalities,
coefficient enumeration and Python implementation are outside those statements.

A hand check uses Motor 2, nominal Ld, I = 4 A and t = 1/3. This is cell 85,
z = 1/2. Then id = −2.4 A, iq = 3.2 A, f = 0.055927504 H and
g = 0.2050968 Wb. Direct torque is
4.5 × 3.2 × (0.2050968 + 2.4 × 0.017827504) = 3.56951245824 N·m.
The test checks the integer coefficient basis and OEAL against this value.
It also checks a separate angular grid and nine fixed currents in every
bin for every map and baseline Ld combination.

## Re-reading the graphics

`input.json` records the URL, rendering hash, size and pixels for each figure.
Axes are [left, right, bottom, top], measured from the top left. First three
colors are black, blue and red in scheme order. For an optional offline
audit with Pillow 13.0.0, put the exact rendered files named f10.png, f14.png,
f15.png and f16.png in one directory and run from the checkout root

    python -m experiments.track_f.followup.yan.digitize IMAGE_DIRECTORY

The script verifies hashes and re-extracts all readings. Publisher downloads
at a different resolution require new axes. The numerical replay needs only
the recorded coordinates. Pixel apertures describe reading sensitivity and
carry no probability interpretation.

**Fig. 14.** Take the bounding-box centers of eight-connected dash components.
The script uses color and geometric masks to avoid labels and arrows, without
model curves as selectors. Among 23 green arc marks the largest radial error
from 4 A is 0.00805 A. The other sets include 11 black, 15 blue and 28 red
centers with q inside 1–3.5 A. One additional red center is outside.

For black, invert ρ as above. For blue, use Eq. (20) with d = 0 and fixed
flux ψ = A u + C/u, with A = Ld − 3 a q² − 2 b q − c and
C = (f − Ld) q². For red check whether A u² − (2 d q + e)u + C crosses
zero. Enlarge each center by ±1 through ±5 pixels on both axes. In these
rectangles 0 < u < q, A < 0, A′ ≥ 0 and C′ > 0, as checked using the
largest q. Thus blue flux and red residual decrease in u and increase in q.
Black ρ has the opposite monotonicity. The two opposite corners give each
range. Intersect ranges over dashes. In `fig14.csv`, a lower endpoint above
the upper endpoint means the intersection is empty, including for inferred q0.

At ±5 px, black gives ρ between 0.11281 and 0.12505 A⁻¹. Each Motor 2
baseline range in the gain proof includes this entire interval. Black alone
cannot distinguish L1. Blue at identified Ld requires 0.26725–0.28823 Wb,
above the fitted maximum 0.2291 Wb and Table 1's 0.236 Wb. At nominal Ld it
requires 0.20725–0.22366 Wb. A common q0 for black and blue in marker support
is possible at 1–1.369 A with nominal Ld, but disappears at ±3 px. Red hits
2/28 and 28/28 rectangles at identified and nominal Ld. No inferred parameter
feeds the torque calculation.

**Figs. 10c, 15b and 16c.** In each horizontal tenth of the panel choose
the column nearest its center where all three colors are visible with
vertical spread at most four pixels. Use median rows per color, excluding
legends and borders. The x coordinate is shared across curves and may lie
on an interpolated line. Fig. 16c has one empty bin. In `trace.csv` the
figure index identifies the panel. Each pixel row in the JSON is
[x, y1, y2, y3]. Baseline 1 uses q0 = 0, 2 uses the lower marker limit,
3 uses Table 1 and 4 uses Figs. 3 and 6. Scheme 2 varies f and freezes
only flux. Scheme 3 uses both fits and baseline code 0. Error is model
minus graphical reading. In 446 rows, 86 q commands fall outside the
marker overlap. These rows remain flagged. The rows repeat 29 graphical
columns under different hypotheses.

`panels.csv` includes both overall errors and comparisons on identical
columns supported by **every** command variant. On those columns each
baseline and each scheme gives the same ranking of Ld by mean absolute
torque error. The size of the error differs. Scheme 3 gives

| Source | Matched columns | Identified Ld (N·m) | Nominal Ld (N·m) |
|---|---:|---:|---:|
| Fig. 10c, Motor 1 | 10 | 3.27054 | 3.61430 |
| Fig. 15b, Motor 2 locked | 6 | 0.09212 | 0.02323 |
| Fig. 16c, Motor 2 rotating | 5 | 0.11835 | 0.19627 |

The locked and rotating results favor different choices. Section 4.4
describes a scale and 10 cm arm versus a rotating torque transducer.
Raw paired records, uncertainty and exact speeds are needed to resolve this.

## Separate rated-speed diagnostic

`ratings.csv` tests the original intercept choices at both Table 1 ratings.
Use nominal R, 800/400 shaft rpm, 200/100 V dc, three pole pairs and
12/4 A respectively. With F = (−f q, Ld id + g), Eq. (1) gives
v = R i + ωe F in steady state under ideal compensation. OEAL
`decoupling_voltage` uses mechanical rad/s and the four-field adapter from
the first study. The speed ceiling is the positive root of
‖F‖² ωe² + 2 R T ωe/(1.5 p) + (R I)² − Vdc²/3 = 0, converted to shaft rpm.
Check it against native voltage. At zero electrical angle, OEAL
`average_svpwm` supplies the circular limit and duties. Verify the delivered
voltage via Clarke and the required voltage via the power identity
1.5 i·v = 1.5 R I² + T ωmechanical. At 12 A Motor 1 scheme 3 needs
116.843 V at identified Ld or 115.083 V at nominal Ld versus 115.470 V
available. The respective ceilings are 789.92 and 802.89 rpm. Clipping
does not predict the resulting currents or shaft torque. No time stepping,
dead-time fit or assumption about the speeds in Figs. 10 and 16 is made.

## Synthetic native current-loop experiment

The additional dynamic evidence is an **interface test**. The paper supplies
electrical values and a 100 µs sampling period in Section 4 and Table 2.
It does not supply the PI settings, mechanical parameters, instantaneous
magnetic maps during transients or complete voltage and load histories.
No motion or controller parameters are fitted to its torque measurements.

Use the unmodified [OEAL FOC
runner](https://github.com/lse872317312010/open-engineering-agent-lab/blob/2afcdca77f75e93babd9d613a26ef5111f49a2e3/src/oeal/foc.py).
The controller and plant for each trial share constant Ld, f(q*) and g(q*)
at the **target** q current q*. Each target comes from the same coupled
Eqs. (19)–(21) as the static study. Schemes 1 and 2 use its original
intercept choice for the command. The plant always uses the varying fits
evaluated once at the target. There is no update of differential inductance
during a transient. Motor 2 starts below marker support while its frozen
parameter point is in support.

[OEAL's locked-rotor
test](https://github.com/lse872317312010/open-engineering-agent-lab/blob/2afcdca77f75e93babd9d613a26ef5111f49a2e3/tests/test_pmsm.py#L60-L78)
uses J = 10⁹ kg·m². This artificial inertia gives negligible speed drift.
Use the native defaults of zero viscous friction, initial mechanical angle
and opposing load torque. For the rotating cases impose the initial speed.
[The native step
example](https://github.com/lse872317312010/open-engineering-agent-lab/blob/2afcdca77f75e93babd9d613a26ef5111f49a2e3/examples/foc_step.json)
provides the 20 ms duration, 5 µs RK4 substep, 2000 s⁻¹ bandwidth and
tracking rate, zero delay and 1 ms step time for the standstill cases.
Its parameters are distinct from the Yan rig. Hashes of both originals
appear in `input.json`. Use Table 1 R and bus voltage and interpret the
current rating as the radial reference limit. Native PI integrators start
at zero. The native loop computes decoupling voltage and PI commands, limits
the inverter voltage, then holds the stationary αβ vector for one sample.

| Cases | Motor | Initial speed | Phase reference | Initial condition |
|---|---:|---:|---:|---|
| 1–6 | 1 | 800 rpm | 12 A | Target currents, reference active immediately |
| 7–12 | 1 | 600 rpm | 12 A | Same test at lower speed |
| 13–18 | 2 | 0 rpm | 3.5 A | Zero currents, reference applied at tick 10 |

Within each group, use identified then nominal Ld and scheme order 3, 1, 2
for each inductance. The lower-speed case deliberately combines the Fig. 5
identification speed with rated current to isolate the voltage limitation.
The source does not report this combination. Motor 2 uses the upper limit
of overlapping fit markers as a conservative reference amplitude in the
Fig. 15b standstill range. The source gives no step schedule for that plot.

**Replay and clocks.** `native_configs.json` contains independent case objects
keyed by case number. An individual object's JSON can be passed directly to
`oeal.foc_io.run_foc`. Tests compare all 13 named fields exactly for cases 1
and 13. Ignore generic benchmark grading for this fixture. `native_foc.csv`
preserves the native control stream through `oeal.studies.stream` and adds
case ID, tick, local native torque and residuals. The result's `native_units`
maps every field. Time restarts at zero per case. Each has 200 commands and
201 states. The endpoint repeats command fields from tick 199. Residuals at
state k concern the interval ending at k. Zero placeholders occupy the first
state and also the first interval for the previous-duty control.
`native_cases.csv` reports each operating point, motion and errors in SI,
with dimensionless indices and counts. Its saturation duration and voltage
violations use `oeal.metrics.current_step_metrics`. A clipped command can
respect the ideal voltage limit.

**Independent physical check.** Reconstruct α = Vdc(2da−db−dc)/3 and
β = Vdc(db−dc)/√3 from the three duties. Rotate by the recorded electrical
angle pθm to obtain initial vd and vq. At constant electrical speed ω = pωm,
a stationary hold gives d(vd)/dt = ω vq and d(vq)/dt = −ω vd. For the state
[id, iq, vd, vq, 1], Eq. (1) then gives a constant matrix M with rows

    [−R/Ld,       ω Lq/Ld, 1/Ld, 0,    0       ]
    [−ω Ld/Lq,   −R/Lq,    0,    1/Lq, −ω ψ/Lq]
    [0,            0,       0,    ω,    0       ]
    [0,            0,      −ω,    0,    0       ]
    [0,            0,       0,    0,    0       ].

Use the first two rows of exp(M·100 µs) for **one interval only**, with
the measured starting currents and reconstructed voltage at that tick.
SciPy's matrix exponential is a reference check. Only OEAL advances the
state. Subtract the observed next currents. Separately test near-locked
intervals using i′ = i + (v/R − i)(1 − exp(−R·100 µs/L)).
Reject a maximum current discrepancy above 10⁻⁹ A or speed drift above
10⁻⁸ rad/s. Across 3,600 intervals the maximum discrepancy was
1.98 × 10⁻¹² A and maximum speed drift was 3.98 × 10⁻¹⁰ rad/s.
Substituting the previous duty produced peak discrepancies of at least
0.005648 A per case. Holding dq fixed instead yielded at least 0.002716 A
per rotating case. At standstill the two frames should agree.

For scheme 3, Motor 1 at 800 rpm with identified Ld clipped on 190 of 200
commands, ending 0.581837 A from its target. At nominal Ld it clipped on
zero commands and ended 0.086828 A away. The 600 rpm identified case
ended 0.086776 A away with no clipping. Motor 2 at identified Ld clipped
on 11 commands and ended 0.279051 A away. These are finite-window vector
errors of the synthetic controllers. The local frozen torques must stay
separate from the common-map gain bounds and the published data.
