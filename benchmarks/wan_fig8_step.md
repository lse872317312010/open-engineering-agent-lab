# Wan Fig8 plateau feasibility and conditional multi-angle current step

DOI 10.3390/electronics15245954, exact publisher CC BY 4.0 VOR,
20 pages, 2,844,856 B SHA256
9c471000a5d88bdf9647c76520e36a68dfaac6e5b94c26b37b5ee65448c68cb2.
Public static publisher URL:
https://mdpi-res.com/d_attachment/electronics/electronics-15-05954/article_deploy/electronics-15-05954.pdf?version=1797564585
Distinct from previous source-transcription 480 pairs /960 single holds.
Original PDF Fig8 on p15 exact embedded JPEG SHA1511d5fa…c1e3a8, no original
image, pixels, trajectory or source data distributed. Table1 has blank pole
pairs, R=.0255Ω, Ld=.007H, Lq=.045H, ψ=.0883Wb. Table2 Vdc311V,
PWM10kHz, control20kHz means 50µs update, Kp19.792/26.7035 V/A,
Ki1193.8052 V/(A·s) both, Ka .050525/.037448 A/V.

Fig8 reported operating points mechanical 1500rpm/9Nm, 2500/6.75,
3000/4.5. Extract only proposed red solid q and dashed d at three
late plateau apertures, avoid legends; y-grid 0 and +15A calibrated
with ±1px zero, ±2px spacing and ±3/5px ink guard. Red q coverage 100%,
d dashed ~51–58%, no hidden points interpolated. Center d/q targets
[-6.63246,15.22388],[-4.99071,11.40335],[-3.28125,7.61029] A are
display centers, not recovered command trajectories or precise measurements.
Critical source amplitude-invariant dq assumption: using constant-L
native torque law 1.5p(ψ+(Ld−Lq)id)iq, p=1 cannot supply the listed
torque command within any of those rectangular intervals even with
zero losses. Effective p intervals at narrow guard 1.0850–1.2375,
1.3103–1.5418,1.6744–2.0536. They are disjoint (also wide).
Native torque corner check independent; these are command versus
conditional stationary electromagnetic torque consistency, not measured
load or author actual normalization. For p>=2 both |vd| and vq are
monotonically increasing in p in the observed sign domain, giving
conservative resultant voltage lower bound 210.248/261.043/209.749 V
vs absolute hexagon vertex radius207.333V. Wide guard 208.662/258.403/
206.613V: third alone unresolved; first two still excluded.
Thus no common positive integer pole-pair count supports all conditions
under the stated model/normalization/zero-loss steady comparison.
Fig7 prose approximate final d−6.5/q15A at3600rpm, explicitly
conditional ±.5A independent aperture: even p>=1 needs ≥246.608V,
outside absolute radius. These are conditional necessary bounds, not
a claim of author error or actual hardware impossibility: source
normalization/controller parameters, motor pole pairs and detailed
steady-state reference/torque convention remain unknown.

Conditional current-only model p=1; not a source matched torque case.
Source plateau centers assumed step references at 1ms; zero currents
initially, ideal rotating speed fixed, conditional rotating flux
feed-forward per Eq11 and explicit same-issue back-calculation
Ki*Ts*(e+Ka*(applied−requested)) in rotor coordinates. Actual source PI
and timing realization unreported. Use physically feasible hexagon
rather than circular SVPWM clip; reuse existing projection/reconstruction
and native fixed-speed PMSM. T_radial is Eq1 conditional radial projection,
not all possible source OVM modes; M is minimum-distance; D uses Eq12
signed tangential offset and Eq21 cubic. Raw commanded M>1 outside
prior validated fit scope: D_strict stops; D_capped clips gain *input*
to1 as an explicitly different engineering choice; D_literal extrapolation
is an adverse diagnostic, never silently promoted to recovered source
algorithm. All actual voltages projected and checked physical duty.
Six mechanical angles0–50° per case, five branches and one separate
one-period previous-issued hold M comparator per operating point.
Reference independent analytic stationary ZOH each accepted hold;
eight native RK4 subdivisions. Conditional sampling-grid 10–90% rise
and Eq23 settling both axes 2% step or abs .05/.1A tolerances (author
absolute tolerance and observation details not published).
Finite 1–4ms suffix; no extrapolation of an unfinished response to
a successful settled metric. No original speed-loop/torque optimization,
switching plant or independent hardware.

93 conditional cases; 75 complete, 18 strict stops after 20 warm holds,
total 6360 actual native holds /50,880 RK4 steps, max current difference
4.2633e−13A on completed conditions. All 54 T/M/D-capped cases in main
comparison fail to reach 90% q target and fail settling in visible
window under either tolerance. The Table3 finite reported pooled rise
and settling ranges cannot be reproduced under this conditional model.
D literal extrapolation reaches 90% in 8/18 cases, takes1.35–2.4ms,
no settling, d minimum as low as −53.464A; no fit or source claim.
Conditional T d-min range [−6.6143,−3.3049]A near source range
[−6.62,−3.31]A but incomplete q target; M [−7.5537,−3.3050] vs
source [−10.67,−3.31]; D-capped [−17.4948,−3.3045] vs
source [−7.03,−3.31]. This preserves mismatch and missing metrics,
not manufacturer performance or author numerical acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wan_fig8_step \
 /authorized/exact.pdf --out /private/fresh.json
# same with --verify-only regenerates and compares exact aggregate.
OEAL_WAN_STEP_PDF=/authorized/exact.pdf OEAL_WAN_STEP_RESULT=/private/fresh.json \
 PYTHONPATH=src:. python -m unittest discover -s tests -p test_wan_fig8_step.py
```
Source extraction requires Poppler and optional Pillow; minimal verifies
source identity, reviewed aggregate and small actual native replay
without source image decode. Result SHA256
8bfb094395733ee217ccd115148ffc2ca7d3307de0acc671ac266acff629898d.
No raw source/image/native trace, hardware acceptance or author error claim.

No current magnitude limiter or hardware protection is simulated. The
conditional vector peak (54.29 A) is not a safe operating point or a
matched nameplate current (5.2 A). D-strict applies the gain-domain
guard only outside the hexagon when the gain is needed; M > 1 by
itself need not stop a reference inside the hexagon.
