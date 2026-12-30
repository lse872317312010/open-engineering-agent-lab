# Teler Fig.2 inverter commissioning: bounded voltage-input witness

Existing DOI 10.2478/pead-2026-0002, *Analysis of open-loop current estimators
for current sensor fault compensation in PMSM motor drive*, Power Electronics
and Drives 11(1), pp23–40 (2026), exact publisher CC BY4 VOR, 18 pages,
13,743,813 bytes, SHA256 2d029e926165cd1c5027bc3a6c961e13f84023beb3df9ca0cc838bbfefa56078.
This is separate from the earlier Fig10/11/LUT/SG benchmark. Section 3.1
printed pp27–29 gives inverter commissioning R=1.32Ω, Cout=1.47nF and
dead time3.91µs, and the 4A/5.4V example after compensation (1.35Ω).
Fig2 on PDF page7 xref117, RGB987×488×3, exact decoded bytes SHA
7506447e170afc93ebcaa7f9c26334eb65e80a1e5dcaea2fa84747be81cbf9e9.
The PDF and figure remain operator-local. The article references Bedetti
for the inverter compensation implementation rather than giving its
complete formula; do not infer actual switch-level topology, timing,
bus voltage, current polarity at specific switches or nonlinear Coss law.

Source display only, six positive current points .5,1,2,3,4,5A. Manually
read x/y grid, x=136.5+157.1I with ±4px aperture, zero y360..364, scale
10.9..11.3px/V, solid blue/orange rows with ±2px margin. Explicit regions
exclude legend (blue y35..139 for >=2A, red y245..373). Conservative
display bounds, not raw data or confidence intervals. At 4A, pre
26.106..28.257V, post4.779..6.239V covers printed5.4V. At .5A pre/post
difference8.106..12.477V versus 5A20.176..23.986V. Post residual relative
to R_IC*I includes zero at all six points; does not prove exact cancellation.
Negative lower aperture at .5A is retained; no negative source current
trace or verified reverse conduction. No source curve reconstruction.

Under a **conditional** ideal fixed-sign [+,−,−] current pattern, leg
average signed voltage loss ±Vdc*Td/T and common-mode removal give
4/3*Vdc*Td/T on phase A. This assumes commanded-minus-applied voltage sign,
balanced three-phase winding, one effective dead-time loss per period,
no clipping or crossing, not the actual IC equation. Inversion of source
pre-minus-post display provides a compatible high-current (3–5A) ratio
3.8701..4.4055 MV/s; no common ratio across all six points (lower bound
3.8701 > upper2.3933 MV/s). Reversed sign requires negative bus under
this convention. This rejects the constant hard-sign hypothesis across
all points, not the paper's compensation. 50/100/500µs hypothetical
periods give equivalent bus intervals ~193.5..220.3,387.0..440.6,
1935..2203V: algebraic pairs only (no physical hardware suitability).
For an explicitly constant equivalent C, charge balance C*Vdc/I=Td
yield thresholds .073..083/.146..166/.728..828A. This is not original
nonlinear commutation; actual C definition and leg trajectory unknown.
There is no way to recover actual bus and switching rate separately from
these source display bounds and Td.

Native conditional source voltage-input sensitivity: R_IC=1.32Ω for
physical locked equilibrium, independent VCS parameter set R=1.38Ω,
Ld=Lq=39.7mH, flux=.3484Wb. These latter values are the source PSO VCS
identified parameters, not proven actual electrical plant. Assume phase
A reference corresponds to amplitude-invariant aligned d voltage,
balanced abc [I,-I/2,-I/2], q=0, locked rotor; pole/inertia placeholders
are inert. Physical branch maintained at R_IC*I, comparison voltage
ports fed in standalone native electrical projection (not actual applied
terminal measurement). The 100/500µs sample periods and 10ms horizon are
engineering assumptions, not recorded timing. Compare same source
pre/post apertures, ideal terminal input, and deliberately reversed
correction; source Eq5 at zero speed/q=0 reduces to scalar explicit
Euler, compared to independent exact scalar RL hold and native OEAL RK4.
No PWM/inverter solver or actual source estimated currents. Guard is
numeric |id|>6.6A based on published rated-current number; not assertion
of physical RMS/peak convention, overload protection or hardware limit.
First violating hold and partial prefix are retained without claiming
complete-response metrics. 96 cases/4,915 holds,28 stops: wrong
pre-port 18 and reversed 10, no post/ideal/physical stops; max native
reference error1.476e-11A. At 4A/100µs, physical4A; ideal voltage VCS
3.948935A, source post aperture predicts3.842286..4.152883A after10ms;
uncompensated reference midpoint stops at5.3ms and reversed at2.5ms.
These are conditional standalone estimator sensitivities, not the
paper's measured errors or current-loop trajectories.

A separate stipulated 1→4A **voltage-reference** change from static
source display midpoints gives aligned versus one-sample stale
difference .0097441/.0483835A under 100/500µs, four actual native holds.
Independent exact difference matches ≤1.44e-13A. This is not a source
step, recorded epoch or actual control-loop delay. No hardware/scientific
acceptance, no inferred source timing. Generic paper PDF extractor was
not available in this isolated run; the source-specific exact PDF and
derived figure pins are separate and do not change generic admission.

Run with local exact source and a fresh output path (existing safe
two-file publisher). The optional RGB fixture is exact decoded source
bytes and must match independent pinned PDF and RGB hashes; this permits
true minimal NumPy interpreter without PyMuPDF. Full run decodes actual
source directly; do not distribute raw RGB/PDF.
```sh
PYTHONPATH=src:. python -m benchmarks.teler_inverter_commissioning \
  --pdf /authorized/article.pdf --output /local/result.json
PYTHONPATH=src:. python -m benchmarks.teler_inverter_commissioning \
  --pdf /authorized/article.pdf --rgb /authorized/fig2.rgb --output /local/repeat.json
```
Normal/minimal exact-source tests use OEAL_TELER_IC_PDF and optionally
OEAL_TELER_IC_RGB. Missing source explicitly skips the source test.
