# Wen staged FCS-MPCC: existing DOI, new conditional native loop

Wen/Chen/Yu, Energies 2026 19(16) 3745, DOI
[10.3390/en19163745](https://doi.org/10.3390/en19163745), 21-page CC BY 4.0
publisher VOR, SHA-256
`ffdfcf894e5a355fd71d86eca161d1befbde0bc07f9c2125600f302f19bdd876`
(16,547,217 bytes). The existing `frontier_wen_rls.py` remains unmodified:
it imposes exact current endpoints and does offline RLS, **not** an adaptive
FCS closed loop. This separate experiment reuses its independent augmented
matrix exponential and OEAL's existing fixed-speed native plant integrator,
Clarke/Park and RK4. Source PDF and five relevant core files are hash-checked
before the simulation imports; no source text/image/raw experiment export.

Run:

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wen_fcs_staged \
  --pdf /authorized/wen.pdf --output /local/fresh-result.json
```

## Source conditions versus assumptions

Table1 gives true Ld/Lq 21.6/39.7 mH, PM flux 0.92 Wb, five pole pairs,
100 µs. Section5 fixes 200 rpm mechanical, id ref −5 A, iq ref +10 A.
Fig6 model Ld/Lq = 10.8/59.55 mH; Fig7 = 32.4/19.85 mH. No correction
before 1 s, RLS stage 1–1.2 s, PI/RLS afterwards to displayed 1.4 s.
P0=1e4 I, lambda=.995, ±50% nominal bounds. Eq21 Kp=1 and Ki=1/(10Ts)
=1000 s−1. The paper does not state R, DC bus, deadtime magnitude,
switch/ADC exact implementation, actual initialization or code, or raw
data. R=.3/.6 Ω, bus 300/150 V are explicitly conditional, not numbers
inferred from figure fitting. Ideal switch vectors, zero deadtime,
fixed-speed electrical projection (no mechanical load simulation), same
known synthetic R in plant/model, initial current at command, zero
initial held vector, no source unknown antiwindup. Native RK4 two
substeps per held stationary vector. The source Eq3–7 Euler predictor
evaluates current at k+1 using held vector, at k+2 using candidate with
angle k+1; it chooses eight switch states with deterministic lowest-index
tie. Actual applied hold is queued from previous selection. Independent
complex-rotation/scalar recurrence independently checks all candidate
costs and regret. Exact rotating-input augmented plant transition
independently checks native hold integration; no alternate plant solver.

At each sample after 1 s we update RLS using observed current increment
and held-voltage prediction residual. A block two-row covariance update
for one lambda per tick is an interpretation of the source scalar
Eq14–16; independent information-form update checks same prior before
projection. PI begins on first held interval starting 1.2 s, and uses
old-state integral, initialized zero at that stage. Covariance starts
at 1e4 I at activation, preserved across PI activation. Source data
does not resolve these implementation choices. Windows record endpoints
0.8001–1.0, 1.1001–1.2, 1.3001–1.4 s (late portions of source stages).
Estimate values are after update; active-model end values are model
used in the last recorded hold, before that endpoint update.

## Competing interpretations

For active model M = M0 − theta, Eq11 relates residual e to X
times active-minus-plant mismatch. With theta as a total correction
from M0, a direct target e in Eq18 gives steady identity
e = X(delta_total − theta); RLS target X theta conditionally admits
theta = delta_total/2. PI can add the residual integral. Rebased target
e + X theta instead estimates total mismatch consistently. The source's
Eq18 diagonal prints predicted/compensated error, unlike Eq11 actual
current increment. Include direct-increment, rebased-increment,
literal PI diagonal, fixed-model comparator, stale *ID error voltage
angle* only, opposed sign model update, limited-bus and alternative-R
conditions. Correction projection uses ±.5 times Table1 plant L.
No silent correction, no posthoc gain optimization. Negative stops,
clipped updates and missing stage metrics retained. Current guard
>100 A and nonpositive model inductance check stop conditional execution
before further unsafe numerical division, not hardware protection proof.

Fig6 expected model−plant mismatch −10.8/+19.85 mH. Source text middle
d estimate +~5 mH but Fig6c display negative ~−5 mH; q +~10 mH.
Final displayed/text d/q ~−10/+20 mH. Fig7 declared model−plant
mismatch **+10.8/−19.85 mH**, yet text and Fig7c labeling give
d −20/q +10 mH. Opposed axis-label hypothesis yields d +10/q −20,
which matches expected signs/magnitudes but is not asserted as the
actual author implementation or paper error. Both recorded. Fig6c and
Fig7c are original simulated display/readings, not measured hardware.
Source listed gains with discrete characteristic polynomial yield
roots 0/.9 for Kp=1, KiTs=.1, whereas author states .9048 (exact
first-order ZOH exp(−.1)). The conditional forward-Euler first-order
Nyquist gain .1/1.9 is not directly comparable to stated high-frequency
noise gain <.001 without identifying the author's noise port. No
source noise/stability conclusion.

## Actual native results

12 conditions, 160,002 held vectors, 320,004 RK4 substeps, 32,002
RLS updates; two guard stops at tick 10001. Max native-vs-exact error
1.31e−11 A, independent RLS estimate 2.92e−14 H, candidate costs under
the declared numerical tolerance. Nominal here means the **conditional**
300 V/.3 Ω assumptions. Mid/late means below are not fitted author data.

| Case | late no-PI theta d/q mH | late PI theta d/q mH |
| --- | --- | --- |
| Fig6 direct increment | −5.431/+9.796 | −7.644/+19.462 |
| Fig6 rebased increment | −10.799/+19.711 | −10.800/+19.407 |
| Fig7 direct increment | +5.381/−9.967 | +7.992/−19.776 |
| Fig7 rebased increment | +10.704/−19.849 | +10.415/−19.850 |

Direct-target pre-PI near-half magnitudes offer a conditional mechanism
consistent with source Fig6 middle stage, not exact reproduction. Fig6
direct prediction RMS d/q .3532/.0967 A → .1179/.0509 → .0539/.0067.
Rebased d error is lower before PI, q prediction RMS .0021→.0034 from
no-PI to PI, adverse. Fig6 PI does not bring d estimate to nominal
mismatch at the declared horizon. Source raw gains/voltages/deadtime
still unresolved. Fig7 literal-diagonal is adverse despite continuing:
4000/4000 clipped updates and q prediction .2059→.5945→.6583 A RMS.
Fig6 literal and opposed-update sign both hit nonpositive L at 10001,
retaining absent later windows. 150 V direct prediction q RMS improves
.0162→.0015 A, yet q tracking error worsens 3.1081→3.24 A RMS;
prediction accuracy alone cannot establish correct closed-loop control.
Stale ID angle and alternative R results also retained in aggregate.

Independent numerical references validate computation under declared
conditional model only. No exact original numeric acceptance, no
hardware/scientific claim, no original source data, no additional DOI.
