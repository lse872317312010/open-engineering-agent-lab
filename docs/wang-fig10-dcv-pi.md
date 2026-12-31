# Wang Fig10 DCV-PI nominal analytical curve, no fit

DOI 10.1631/FITEE.1601390, exact local 13-page publisher PDF
1,354,191 bytes, SHA97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d.
Redistribution rights not asserted; no raw source PDF, raster, vector path
or original curve reconstruction. Source Eq13/14 pp573–574, Eq22 and
Fig10 p576, Table1 Rs=.171Ω Ls=3.521mH Ts=100µs, electrical200Hz,
all three nominal closed-loop bandwidths500Hz. Prior two-2DOF analysis
pinned, no previous controller replay. DCV-PI was not modeled there.

Let x=exp(−j2πf/fs), a=exp(−RsTs/Ls−jωTs),
b=(1−exp(−RsTs/Ls))/Rs × exp(−j2ωTs). Source Eq13
R=K exp(j2ωTs)(1−ax), S=1−x. With g=K
(1−exp(−RsTs/Ls))/Rs, Eq14 reduces to H=gx²/(1−x+gx²).
The article does not explicitly establish the author's BW criterion.
Conditional half-power definition is corroborated by source 2DOF p1=.5464
(500Hz magnitude .707082586, −3.010597dB). Let q at 500Hz and
c=Re((1−q) conj(q²)), d=|1−q|²; for H²=h², positive root of
(1/h²−1)g²−2cg−d=0 is chosen, never fit to plot values.
Exact half power gives g=.2015622726, K=7.11425514 V/A;
literal rounded −3dB gives g=.2018430298, K=7.12416463.
Negative roots rejected; for these g<1/3, the magnitude denominator
is strictly increasing for 0<θ<π (derivative 2sinθ[(1+g)−4g cosθ]),
so this is first descending bandwidth crossing. Source exact implemented
K remains unavailable. This is not optimization from digitized artwork.

Source Eq22 full characteristic is (1−ax)S+bx²R.
Syp=bx²S/full, A/V, retains canceled plant pole; Syb=−bx²R/full,
dimensionless, legitimately cancels that factor. Independent direct
feedback quotient and factorization agree within 1e−15. Negative
voltage denominator omission and reversed signed frequency are retained;
stationary DC is −.02 at 200Hz electrical, not +.02 or synchronous DC.
Syb magnitude symmetric, Syp not. No phase or raw noise waveform inferred.

Exact source Fig10 legend visually checked: DCV-PI teal dash-dot
(not orange 2DOF-1 or blue 2DOF-2). Path IDs9420 (main voltage);
9435/9436 (voltage inset); 9473 (noise); both legend swatches
9447/9481 and exact filled teal paths checked. Reuse prior axis calibration,
nine signed -0.08,-.05,-.03,-.02,-.01,0,.02,.05,.08 and .75/1.5-point
apertures. Three views, 27 comparisons per gain (54 including alternate
bandwidth); voltage inset and main view of same nine points are not
independent repetitions. Line segments clipped, Bezier hull bounded,
missing dash never interpolated. Display support only, not confidence
interval or numeric source reference; no raw curve points exported.

Both gain hypotheses have 25/27 primary and 26/27 wide in-support.
Primary main-voltage zero misses narrowly ([.001042,.078165]A/V vs0),
wide includes zero; inset −.02 above axis has no primary vector support
and wide is axis-ceiling-not-numeric. No remaining wide numerical miss,
but cannot certify clipped/missing resonance. At −.02 half-power Syp
3.390681A/V lies in broad main [.290900,3.425741]; noise .930611.
Removing canceled pole gives difference3.374253A/V; sign reversal
magnitude difference3.325000A/V. Main support broad near resonance,
not exact magnitude agreement. Nominal modeled frequency response
consistent at readable points; source complete numerical reproduction,
original gain, closed-loop experiment, native physical and independent
hardware acceptance remain unknown. No additional synthetic simulation.

Stdout only, private operator-supplied exact PDF:

PYTHONPATH=src:. python -m benchmarks.wang_fig10_dcv_pi --pdf /absolute/private/paper.pdf
