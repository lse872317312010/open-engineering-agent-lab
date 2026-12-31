# Zhu/Howe classic 4.4 Fig12 slot-opening display bounds

DOI 10.1109/60.900501, exact institutional PDF source
https://eprints.whiterose.ac.uk/id/eprint/889/1/zhuzq20.pdf, printed IEEE
p412, PDF page index6. The accessible indexed PDF and web-rendered
page were reviewed independently by two agents. Repository historical
PDF SHA 0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db
is not a new binary verification; no original file bytes loaded this
round. White Rose reuse notice permits private study; no source PDF,
image, derived figure, reconstructed waveform or source-image export.
This is a manual bounded display reading, not automated digitization,
experimental uncertainty or raw author samples.

Fig12 axes: slot opening mm x=1…5, peak cogging torque Nm y=0…4;
the figure is an analytical design display, not measured torque.
Only interior 2,3,4mm reviewed, no endpoints or interpolated trace.
1224×1584 renderer, axis centers x153…557 and y140…426. Reviewer A
manually bounded visible ordinate y pixel positions at x≈254/355/456
using broad boxes including dashed traces (no reconstruction); y
axis endpoint uncertainty independently ±2 pixels. Reviewer B made
a blind independent read before access to A's bands and supplied
conservative direct Nm intervals. Take the **union hull** of both
reads, never their intersection.

Width | geometry | reviewer A y pixels | reviewer B Nm
--- | --- | --- | ---
2 | 12/4 | 363…379 | .73….90
2 | 6/4 | 392…407 | .32….47
2 | 9/8 | 408…423 | .11….24
3 | 12/4 | 301…318 | 1.59…1.77
3 | 6/4 | 363…383 | .73….90
3 | 9/8 | 393…412 | .25….40
4 | 12/4 | 229…248 | 2.57…2.76
4 | 6/4 | 326…345 | 1.23…1.40
4 | 9/8 | 381…398 | .43….57

A's interval comes from all four combinations of upper/lower tick
positions and two trace-band endpoints, torque=4*(zero-y)/(zero-top).
Use exact rational arithmetic to preserve conservative extrema.
No statistical confidence or guaranteed true raw values.

Source Eq3 empirical factor Ct=gcd(slot,pole) gives 12/4→4,
6/4→2,9/8→1. It is not a first-principles amplitude law. At each
width assess compatibility (not proof) of 12/4 vs 6/4 factor 2
and 9/8 vs 6/4 factor 0.5 using independent interval division;
also intersect per-geometry torque/Ct intervals for a possible
common coefficient at that width. Across widths use no-fitted-curve
tests: adjacent ordering, endpoints 2→4 strict increase, and whether
precisely proportional-to-width scaling (ratio 2 for doubling width)
can explain each geometry's envelopes. A rejected simple relationship
is a source-display conditional discriminator, not an author mistake.
Any inconclusive order or ratio remains unresolved. No extrapolation
outside 2…4mm nor chosen slot depth, airgap, saturation or field model.

Previous Fig2 measured/analytical, Fig3/5 slot factor, Fig9(c) arc,
Fig10/11 skew and native harmonic studies not repeated. No FEM simulation,
controller, original numerical acceptance or hardware validation.
