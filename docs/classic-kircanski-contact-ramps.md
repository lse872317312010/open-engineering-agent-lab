# Kircanski/Goldenberg classic 7.4 Fig6–9 contact torque transmission

Exact authorized coauthor journal PDF [DOI 10.1177/027836499701600207](https://doi.org/10.1177/027836499701600207),
IJRR 16(2) 214–239, 26 pages, 2,287,736 B, SHA256
8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6.
Printed pages222–225 Fig6–9. Source original measured motor load cell
torque already multiplied by gear ratio N=50, joint torque sensor, and
rotor angle scaled by −0.25 or divided by gear ratio. No additional
multiplication of plotted torque; ratio to already reflected input
is not overall gear efficiency or power ratio. Source stiff contact
slow/fast ramps and soft contact using 5 mm sponge. Source says soft
input/output more transmissive and rotor excursion approximately fivefold.
No raw source image, plot line series or original data redistributed;
no license assumed for redistribution.

Private original PDF 2 px/point grayscale; visually reviewed late
time/vertical channel regions away from annotations. Three independent
dark thresholds80/100/130; ≤8 dark pixels per vertical column rejects
dense labels/grids; ≥80% column support. ±2 PDF point independent axis
ticks and ±1 point trace locations. Selected same-column torque
difference uses common vertical scale and cancels common zero; ratio
retains axis/trace guards. These are conservative display intervals,
not measured statistical confidence, synchronized acquisition or
unseen peak/continuous-time guarantees.

Actual selected late joint torques [Nm]:
- stiff slow [5.166,5.552], stiff fast [4.320,4.670], disjoint;
- soft slow [7.979,9.814], soft fast [8.755,9.941].
Soft late windows need not be saturated plateaus. Hard fast input line
exits upper chart boundary; no hidden reflected motor torque value or
ratio inferred. All three visible paired conditions have different
output/input magnitude index intervals: hard slow .448–.503, soft slow
.620–.731, soft fast .803–.868. Their additive torque deficits also
have no common value: 5.339–6.570, 3.321–5.249, 1.430–2.303 Nm.
Neither one fixed transmission ratio nor one additive torque offset
describes the selected source conditions. Not a general mechanical
efficiency or physical friction attribution.

Additional nominal reflected-input center selection 10.9–11.4 Nm,
hard slow vs soft fast, retains ≥25/24 paired visible columns per
threshold, broad input ranges overlap but output intervals disjoint:
hard5.166–5.539 vs soft8.755–9.833Nm. Not exactly matched source
operating points or proof of contact-only causality; ramp speed and
motion differ. A universal output cap equal to either displayed
hard-contact plateau is incompatible with the larger soft-contact
output. The stiff plateau can not be interpreted as a universal input
amplifier limit. Source-text conjecture about teeth/contact is not
independently verified.

Soft/hard selected late scaled rotor-angle ratios 4.013–4.560 slow,
3.816–4.284 fast (same scaling cancels). These are selected late display
windows, not absolute precisely matched excursions or disproof of
source approximate fivefold description. No actual output-angle
synchronized trace, contact force, internal gear torque/energy,
motor position dynamics or source experimental repeats. No dynamic
plant reconstruction, hardware or full scientific acceptance.
Separate from existing Fig11/12 stiffness/hysteresis, Fig14 FRF and
free-current gates.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_kircanski_contact_ramps --source-pdf /authorized/paper.pdf --out /fresh/result.json
OEAL_KIRCANSKI_PDF=/authorized/paper.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_kircanski_contact_ramps.py
```

Optional PyMuPDF only for source figure; interval arithmetic and
guard tests run in true minimal environment without SciPy. No network.
