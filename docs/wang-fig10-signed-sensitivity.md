# Wang 2DOF RST Fig10 signed sensitivity comparison

DOI 10.1631/FITEE.1601390. Exact 13-page publisher PDF, 1,354,191 bytes,
SHA 97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d.
No redistribution rights asserted; authorized operator-local input only.
Distinct from existing Fig11 root locus, Fig14/15 step and prior isolated
voltage/sensor impulses. No previous simulation replay.

Source Eq22, Table1, Fig10: nominal R=.171Ω, L=3.521mH, Ts=100µs,
electrical200Hz, p1=.5464, 500Hz reference design. Signed f/fs in synchronous
coordinates, x=exp(−j2πf/fs); stationary DC is −.02, not +.02.
Full characteristic (1−a x)S + b x² R equals (1−t x)(1−p1 x)³.
Syp=b x² S/full (A/V; issued voltage disturbance), Syb=−b x² R/full
(dimensionless; measured current noise input, not sensor noise spectrum).
Existing coefficient code pinned. Independent Horner and full factorized
denominator comparison; incorrect reduced tracking denominator retained
as negative, not the disturbance model. No DCV-PI comparison because not
needed for this two-design gate.

Predeclared nine signed ratios −.08,−.05,−.03,−.02,−.01,0,.02,.05,.08.
Exact page8 vector paths: orange continuous 2DOF-1, blue filled dashed
2DOF-2, separate main disturbance (0–4), inset (0–.4) and noise (0–1.4).
Use reviewed axis tick endpoints; each x aperture and y margin .75/1.5 page
points, covering rounding/stroke and sensitivity, not statistical error
or confidence intervals. Line ranges clipped, Bezier sub-hulls bound
curve coordinates, rectangle extents, no raw path export. Missing dashed
support stays unresolved. Inset values clipped by axis ceiling cannot
be numeric comparisons. Source plot is modeled frequency response, not
raw acquired hardware; intervals are display-support bounds, not original
numeric data.

54 comparisons (three panel views, same 18 source frequencies/design pairs
for each port view), primary49 within, wide52 within. Two wide remaining
are disturbance inset 2DOF-1 exceeding displayed .4 ceiling at −.03/−.02,
not numeric misses; narrow has dashed/no vector support. Main disturbance
and noise all18 each inside primary support. At −.02 the two Syp magnitudes
3.88703/.155818 A/V, compared to main primary bounds [.5945,3.9218] and
[.13236,.20948]; broad first bound due near resonance, cannot claim exact
matching peak. Noise .940314/.973615. Full characteristic parity <8e−13;
wrong reduced denominator error >3.86 A/V at first branch −.02.
No source measured disturbance magnitude, ADC noise, phase, sample
jitter, bus or actual hardware acceptance inferred. No raw source or curves
reconstructed. Actual original numerical and hardware gates unchanged.

```sh
PYTHONPATH=src:. python -m benchmarks.wang_fig10_signed_sensitivity \
 --pdf /exact/source.pdf --output /private/new.json
# --verify-only compares exact existing aggregate.
```
