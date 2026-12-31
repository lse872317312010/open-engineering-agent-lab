# Sarigiannidis source-display normalization and copper loss

DOI [10.3390/en19245979](https://www.mdpi.com/1996-1073/19/24/5979),
Energies 19(24), 5979 (2026), CC BY. Publisher indexed Table 1, Eqs. 4 and 15
and Figs. 10–11, 18–23 inspected; eight official JPEGs, not original PDF
bytes or raw measurements. Exact public image origin is
`https://mdpi-res.com/energies/energies-19-05979/article_deploy/html/images/`,
with `energies-19-05979-gNNN-550.jpg` names and pinned size/SHA256.
No raw source redistribution. The earlier 72-case dynamic study is not rerun.

Table 1: p=5, Ld=Lq=.215mH, torque constant .14Nm/Arms, voltage constant
8.5V/krpm, rated21.6Arms and3000rpm, stator resistance printed .04mΩ.
Conditional ideal amplitude-invariant peak dq, RMS phase-current torque
constant, and sinusoidal back-EMF imply flux .01319932658 Wb.
Phase peak/RMS and line-line peak/RMS Ke are respectively 6.91115,
4.88692, 11.97047, 8.46440 V/krpm. Only line-line RMS rounds to printed 8.5;
this supports a convention hypothesis, not an exact manufacturer definition.

For §4.2 experimental Figs18–23 (not §4.1 Simulink simulation), choose x=208..249 inclusive in each of two speed panels,
roughly 1000–1250rpm, not 3000rpm (pre-field-weakened plateau,
separate display panels).
Pixel calibration uses the actual per-panel y endpoints; blue RGB excess
over both red/green by >20 and >40 gives independent sensitivity extrema.
For §4.1 Simulink simulation Figs10/11 conventional red use the separate roughly .5–.7s windows,
x=205..272 and195..265. This is not a raw trace, synchronized sample or measured copper/current pair;
Figure11 load changes .4→.8Nm at1s whereas Fig10 narrative describes
.2→1Nm at.8s. No current from Fig11 itself is available; no pairwise
power/current regression or author model identification. Exact retained
pixel extrema and coverage, two guard widths ±2/±4 pixels, all in runner.
Optional Pillow scan checks the frozen extrema/coverage against actual
JPEG; ordinary minimum runner checks source byte hashes then uses reviewed
display calibration without library-dependent color decoding.

At each guard width, 6/6 displayed q-current intervals overlap sqrt(2)
times RMS title current, 0/6 overlap unscaled RMS current. Native static
OEAL electromagnetic torque function (not load/shaft torque nor a plant
integration), evaluated at both inferred current endpoints, agrees with
Eq4 independently expressed as Kt*Iq/sqrt(2). 12 comparisons total.
At ±2px, 5/6 torque display intervals overlap ideal electromagnetic bounds,
Fig20 does not; ±4px, 6/6 overlap. Guard-sensitive difference cannot establish
source error, load losses, or exact normalization; no shaft dynamics or
parameters are inferred, and placeholder inertia is unused by static port.

Eq15 at id=0: 1.5*Rs*Iq_peak². Literal 40µΩ versus distinct 40mΩ hypothesis,
no fitting. Fig11 conventional copper loss with ±2px spans21.6667–22.6667W;
required Iq under literal596–619A across the wider ±4px guard, against
18.86–19.58A under the 40mΩ hypothesis. Fig10 conventional Iq has
wide18.33–20.61A display interval; conditional cross-figure voltage-independent
loss overlap only for 40mΩ, both widths. If 60Arms is merely used as
a conditional current envelope, not proven hard drive limit, literal
copper loss is at most .432W; 40mΩ yields432W at that envelope.
No proof author used a specific Rs, no simultaneous copper/current records,
no converter loss parameter, no dynamic PLL/PI/FW or independent HW claim.
Source Table2 actually gives 800Hz current bandwidth; previous fixture gain
formula remains a hypothesis rather than an identified author gain.

Run with existing dependencies, optional local Pillow scan on a machine with
Pillow installed:
```sh
PYTHONPATH=src:. python -m benchmarks.sarigiannidis_unit_display /private/images --output /private/fresh.json
# --scan-display independently verifies frozen color extraction; optional Pillow.
# --verify-only checks exact existing bytes instead of overwriting.
```
