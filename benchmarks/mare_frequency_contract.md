# Maré 2022 source-pinned frequency-quantity audit

Source: J.-C. Maré, DOI [10.3390/aerospace9060314](https://doi.org/10.3390/aerospace9060314),
open-access publisher edition, 22 pages, 4,799,815 bytes,
SHA-256 56f35bfada94932239db6df11be193d8a7094491ae35950de39b58d9fab2aa9c.
The first-page license is CC BY 4.0. The actual equation pages 5, 8, 10
and Figure 4 page 6 were visually reviewed; PDF source is not redistributed.

This is a generic analytical servo transfer/phase-definition witness, not
a virtual aerospace system model, target deployment, native PMSM simulation
or original author numerical/physical acceptance. No hardware timing is
inferred. The source declares position tracking at -45 degrees and
-3 dB separately. Eq5 (zero disturbance, ideal sensor, unsaturated
I-P position pursuit) gives normalized p = physical s / speed-loop
natural angular frequency, with p = j*omega_bar:
L = kbar/[p*(1+2*zeta*p+p^2)], tracking T = L/(1+L).
This derives normalization directly from Eq5 rather than assuming the
printed Eq9 double-frequency notation is a new physical time variable.

The frequency axis is dimensionless omega/omega_n, with explicit
continuous-time/no-sample-clock provenance. The existing OEAL magnitude
crossing API (reproduce_hu_fscd.crossing) is reused only for tracking
half-power and open-loop unity. A scoped typed transfer audit measures
tracking -45 degrees separately and checks all three by independent
real-polynomial roots. An untyped CSV, mislabeled Hz, false sample clock,
wrong transfer, modified complex response, wrong source or nonfinite
samples is refused. The typed witness is eligible for the source's
declared phase definition, not automatically a physically measured
bandwidth or an exact original operating-point claim.

In the source page 7 I-P comparison at zeta=1.3, the reported two
dimensionless crossings are .0937 (-45 degrees) and .1601 (half-power).
Using the Figure 4 stated loop-gain/frequency ratio .723 as a product
conditional gain .1601*.723=.1157523 gives crossings .09373269,
.16034521 and open unity .11241217; phase margin 73.51060 degrees.
Tracking magnitude at -45 degrees is -1.100879 dB, explicitly not
-3.0103 dB. The prose's literal division .1601/.723 instead yields
.15941530 and .34204809. Do not repair these source expressions silently.

Another source conflict: page 5 states max normalized -45-degree metric
.287 and normalized gain .58, but Figure 4 gain axes end at .4/.3.
Combining separately stated zeta=.54 and gain=.58 only as a diagnostic
produces .45177784 phase, 1.11837131 half-power, and .63802859 open-loop
unity (40.71-degree margin). A separate chart-like candidate
zeta=.58,k=.287 gives .23566449/.60074519/.29432970 (69.50-degree margin).
These candidates are not an exact author optimum, and the source chart
is not numerically fitted. Both alternatives remain visible.

Sampling lag: Eq10 uses a second-order Butterworth filter at fs/2
and ZOH phase plus processing delay. The source's exact printed
2.8 coefficient is retained separately from the physical Butterworth
sqrt(2)*2 coefficient. Ratio n=fs/f > 2 is dimensionless; the table
uses zero processing delay and a separate explicitly conditional
nonzero processing example, not a real hardware clock.
At n=4.35 the printed lag is 80.6012 degrees and the independent
Butterworth filter magnitude is -0.189854 dB, not within .003 dB;
the latter bound requires n>=12.33554. The approximate Eq12
10-degree allocation gives n>=34.04, whereas independent root of
the printed Eq10 requires n>=34.06196. In the PDF Eq13 uses >=,
but Eq17 literally uses <=. For example n=17.02 is admitted by
the literal upper bound and violates 10 degrees; n=68.08 is rejected
by that bound but meets 10 degrees. These are scoped mathematical
counterexamples preserving the published glyph, not hardware settings.

```sh
PYTHONPATH=src:. python -m benchmarks.mare_frequency_contract \
 --source-pdf /private/exact-source.pdf --out /private/fresh-report.json
PYTHONPATH=src:. python -m benchmarks.mare_frequency_contract \
 --source-pdf /private/exact-source.pdf --out /private/fresh-report.json --verify-only
```

Set OEAL_MARE_SOURCE_PDF to the same authorized exact publisher PDF
for the actual source test. The remaining tests exercise the typed
scope, negative interpretation and independent analytic crossing without
requiring a physical bench, optional SciPy/control/Pillow or a full
model registry. No source PDF, raw author curves or other private assets
are included in the code.
