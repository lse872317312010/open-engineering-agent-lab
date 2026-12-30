# Gierczyński Fig.16 actual identification procedure — nonlinear FEM native loop

[Energies 2024 17 6096](https://www.mdpi.com/1996-1073/17/23/6096),
DOI10.3390/en17236096, exact CC BY 4.0 PDF (28pp,3,863,038 bytes,
SHA256 4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763).
Exact official measured supplement SHA256
5eb81626c8d7eb80063eaa0421496d849a9c4ad49902457a7e28d9686c5c9649;
companion FEM DOI10.3390/en17194796 official supplement SHA256
d1d1df8c2da700e2536567fbd2ea1d05bb8bba72e7dead7308c66ad37589b35a,
S5 workbook SHA256 cced6502d091bf78ba86174d52239891008760cd7d9ebd1632a96f3a7c0ac588.
No source/raw data redistribution in repository. Previous source static
2084-row and differential-map short experiments are separate; Fig19/20
voltage-step experiment does not publish applied voltage waveform or raw
transient speed, so this benchmark does not reconstruct missing input.

Fig16 pre −100A d/0q waits1s then averages10 full mechanical turns,
target waits3s then averages10 turns, post −100/0 waits3s then averages
10 turns. Fig16 1.0909s nominal at550rpm. Exact measured file Q2 row271
nominal target (−80,100)A, measured plateau (−80.00225,100.00182)A,
electrical speed233.688720703125 rad/s (actual plateau ≈558rpm);
R1=.076316619Ω, R2=.077293663Ω; measured-reference voltage
−47.866497/10.996343V; source derived flux .014188486/.178536272Wb,
torque94.213067Nm. Native model uses nominal rounded command and constant
observed plateau speed (not measured transient speed). Exact 10 mechanical
periods at this speed ≈1.07548s, nearest 100µs sample grid10755 ticks =
10.000191 mechanical turns; each of 3 averaging windows count verified,
full 102265 periods. Source 5kHz PWM double sampling, 10kHz control,
one sample inherited actuation delay, Eq10 prediction 1.5Tsω and source
effective current delay1.31µs after acquisition timing correction.
50µs adverse source ideal-delay approximation is separate case.

Native existing current PI/limiter, conditional source max 600V bus
(actual test bus unspecified), engineering pole-cancellation 200Hz
chosen from zero-current map and .073Ω Table1, map-assisted decoupling,
not recovered author current gains. Same exact measured resistance
endpoints supplied as interpolation between window midpoints, NOT
physical temperature dynamics or independent resistance recovery.
Static current target is exact selected source operating point; results
use actual companion FEM flux/differential maps with independently
interpolated differential matrix, not the measured fitted surface.
Vectorized bilinear lookup equivalent to existing source lookup, native
RK4 nonlinear integration, stationary held voltage rotates across
source clock; measured delay approximated by causal linear interpolation
of adjacent stationary current endpoints. Uses compiled FEM rate and
Eq7 flux estimator for all retained audit points and averaged plateaus.
Source differential map is not guaranteed exact derivative of the
bilinear flux interpolant (previous Gier gate); finite midpoint flux
difference residual reported, not a source-error or energy inconsistency
proof. Initial coarse run at one RK4 substep completed sequence but
local full vs two half-step audit .1397457A exceeded predeclared .1A
bound and was rejected. Fine replay uses 2 native internal steps and
4 independent source lookup/integration substeps at retained anchors
without changing 100µs current-control clock; coarse one-step shadow
kept explicitly. No scientific gate is inferred by refinement.

Actual 3 branches ×102265 periods =306795 full native intervals:
source angle forecast1.5Ts and effective delay1.31µs; omit forecast;
1.5Ts and adverse50µs. Independent anchor local fine gaps
.0241255/.0258068/.0306290A, coarse shadow .14414/.14283/.12902A;
no clipping, max currents141.03/138.77/153.23A. The source timing
candidate returns Rmean .07671176Ω, flux .0201050/.1689325Wb,
torque93.1505Nm vs conditional FEM torque93.1372Nm (+.01336).
No forecast torque89.9459 (model bias−3.1913), adverse filter95.0089
(+1.8718). Source measured-reference torque94.2131Nm; smaller source
difference from adverse filter does not establish correct timing.
Source flux map differences remain. Real PI/gains, actual bus, raw
voltage/PWM/current/speed trace, dead-time LUT, measurement calibration
and physical thermal path not recovered. No source hardware/science claim.

Every computed row included in f64le hash; retains 100ms grid and
boundaries±12 ticks and final row only; source averaging accumulation
uses every sample in all 3 windows. Sparse rows cannot verify omitted
periods or full digest without re-executing the complete benchmark.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.gier_fig16_sequence \
 --source-pdf /authorized/paper.pdf --experiment /authorized/measurement.zip \
 --fem /authorized/fem.zip --out /private/fresh-directory
OEAL_GIER_FIG16_PDF=/authorized/paper.pdf OEAL_GIER_FIG16_EXPERIMENT=/authorized/measurement.zip \
 OEAL_GIER_FIG16_FEM=/authorized/fem.zip PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_gier_fig16_sequence.py
```
