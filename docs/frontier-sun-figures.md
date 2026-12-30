# Sun original PDF figure geometry and scope audit

Xiaodong Sun, Zhihui Huang, Zebin Yang, Gang Lei, Teng Li,
*Improved Model-Free Predictive Current Control for Suppressing Inverter
Nonlinearity and Parametric Time-Varying of PMSM Drive Systems*,
IEEE TIE 72(10), 9866–9875 (2025), DOI 10.1109/TIE.2025.3552258.
This adapter requires the exact user-supplied authorized source
PDF (6,566,355 bytes, SHA-256 pinned in code). No source PDF, graphics
or waveform points are embedded or published. The source text explicitly
restricts redistribution. Use local authorized source only.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_sun_figures --source-pdf /local/private/source.pdf
```

Optional PyMuPDF is needed for source vector extraction; no new core
dependency. Original source pages 9871–9873 were visually reviewed;
path indices/color/counts pinned to geometry observed with PyMuPDF
1.26.6. A decoder that changes the path interpretation fails closed.
This adapter summarizes visible source path geometry, not digitized
raw samples, controller replay, or actual measurements on independent
hardware. Source-native solver remains unchanged.

## Figure 7/8 geometry consistency

The author describes two distinct conditions: Fig.7 400→800 rpm speed
step at 10 Nm; Fig.8 400 rpm with 10→13 Nm load step. Yet the 16
corresponding phase-a, d, q, q-reference polylines (four controllers)
are near-identical after subtracting the fixed PDF-page translation
(263.565, −142.583) points. Ordered path matching uses explicit vertex
correspondence for equal segment counts, and one redundant intermediate
vertex removal with point-to-segment check when counts differ by one.
No free registration/scaling of the curves. Negative unshifted bounding
box difference is retained. Repeated Fig.8 drawing layers are also
quantified. Printed THD values 16.72%, 16.95%, 8.81%, 8.43% appear in
both figures. This supports **published plot geometry reuse**, not a
claim about raw source data identity, fabrication, or scientific
misconduct. The two experiments cannot be independently reconstructed
from these duplicate plotted paths. Author clarification and raw
records are needed to know which condition(s) the plotted graphics
represent.

## Figure 11/12 current windows and metric ambiguity

Vector paths are blue phase-a, cyan actual q, red q-reference, green
actual d (figure labels visually resolved). The bottom frame is −2 A,
horizontal zero reference is 0 A, x-axis 0..0.6 s. Read each panel
axis independently. Visible path windows 0–0.6, 0.15–0.28 and
0.45–0.58 s are separate geometry windows, not author statistic
windows. Every segment contributes to the piecewise-linear path
time-weighted mean/square integral; vertical quantized-x segments
remain in extrema but have zero time measure, no reconstruction
of source sample times. Figure 11(d) contains two complete overlaid
current/ref sets; both are retained; lower set near-matches Fig.11(c)
under independently read axis normalization. No layer is silently
erased or declared to be ground truth.

The source nominal torque equation uses 16 pole pairs, 0.1 Wb flux at
id=0. OEAL's native electromagnetic_torque confirms 10 Nm ↔ 4.1667 A
nominal q-axis current; corresponding visible window q-geometric means
are near 4.12–4.21 A. Inertia/friction/load timing are not independently
reproduced. The mismatch source text explicitly alters controller
inductance not physical plant, and describes simulation whereas
figures' captions say experimental: this is preserved.

Table III visually reads MPCC 200% controller-L q-axis error **0.1179 A**,
whereas paragraph says **0.0179 A**. No silent choice. 50% controller-L
VSINC vs ESO has q ripple 2.9318 vs 2.6928 A (8.8755% higher) and
q error .4297 vs .4206 A (2.1636% higher), an adverse comparison despite
other improved metrics. The Table III d sigma values are greater than
the visible d-axis range-based standard-deviation upper bound for every
panel (even allowing ±0.25 A per extrema). This bound follows Popoviciu
for any distribution supported on that range; it does not constrain
unseen samples outside the plotted support or different time windows.
The paper's sigma statistic definition and acquisition window are not
confirmed, so **do not interpret sigma as standard deviation of these
visible plotted paths**. No author mistake asserted.

All historical Fig2/Eq14 sign, Eq22 flux perturbation, timing, nonlinear
filter, saturation, and native trace failures remain unchanged.
This source evidence reduces admissible publication comparison scope;
does not itself settle controller-port sign or missing filter weights.
No full-loop, publication or independent-hardware gate is admitted.
