# Skarolek et al. 2022: GaN PMSM short-pulse omission

DOI 10.3390/electronics11091503, Electronics11(9)1503 CC BY exact publisher
PDF 15 pages 7,036,479 B SHA256
4225e6c0749dc93a62222ec62888761906e0b438d13cbc913db7d48c60eba59b.
Strict paper-source intake rejects one control glyph p7; actual raw
61,484 B SHA a37407ebdf332916642fb88c0f421ecd3c2a029536654d542fede8b6df2afbe1.
No OCR/cleaning/substitute. Actual visually reviewed PNG pages4/5/6/9/12
and PPM12 at150dpi pinned in entry.

Operator-local source exact PDF and page binaries, no raw distribution.
Render local pdftoppm at150dpi (PNG4–6,9,12, PPM12).

    PYTHONPATH=src:. python -m benchmarks.skarolek_gan_pulse --pdf /local/source.pdf --pages /local/ --output /local/new.json

**Actual source experimental clock:** 100kHz PWM (10us), sample and
control calculation25kHz (40us), LUT update100ms (10Hz). Four carrier
periods per sample/computation; 2,500 calculations and10,000 carrier
periods per LUT update. Does not establish exact ADC aperture, PWM compare
register epoch or 100kHz current-control bandwidth. Measured source
100V DC link, 500W 4-pole motor, 3000rpm rated, R=1.63Ω,
Ld=10.3mH, Lq=10.9mH. Source actual PM flux and PI coefficients missing.

Source Table2 nine measured DC-input current pairs and printed loss
percentage: conventional denominator old current admits7/9 within
rounded current/percentage intervals; final current denominator9/9.
At 2000rpm/200Ω 0.573→0.557A, printed2.87% vs baseline2.792%, and
100Ω 0.747→0.728A, printed2.61% vs baseline2.544%; absolute watts saved
1.6 and1.9W at100V. At25Ω 1.771→1.738A, 3.3W reduction. These are input
power comparisons, not isolated transistor conduction-loss or efficiency
percentage. Fig14 marked displayed temperature maxima61→57°C (4°C),
one same marker61→55°C (6°C); text says hottest6°C, unresolved location/
measurement interpretation, not an author accusation. No numeric source
THD table; Fig10 qualitatively visible current distortion, no original raw.

Fig13 source marked LUT values at P=0..1, 11 points: 6/11 overlap fitted
cubic within 3-pixel vertical guard, all within6-pixel (~0.34 percentage
point) guard; not exact interpolation claim and no extrapolation. Eq10
output is percent, not fractional duty. At P=1 fitted12.152%=0.12152
fraction, min pulse1.2152us at100kHz; also source5/10/20%=0.5/1/2us.
Guard P outside[0,1] (zero displayed origin, 10%–100% measured).

Eq4–6 centered expressions yield negative duties without +0.5 offset;
actual Fig4 shows duty0..1. Independent corrected offset yields max
2.22e−16 native SVPWM parity across720 source-sector angle samples;
tie rules not specified. Eq7 first branch d>dlimit overlaps upper
clamping: first-match leaves618 upper short phase slots at5% threshold,
whereas actual Fig4 shows clipping both ends. Explicit engineering
dual-threshold branch with equality held vs literal-first branch retained;
not source code reconstruction. Native reconstructed stationary voltage
and independent line-voltage algebra agree2.25e−14V. Source Fig5 asterisk
reference/solid distortion labeling may be ambiguous; source geometric
unit vector and15° load angle used only as a conditional normalized
trajectory. 5/10/20% threshold voltage RMS error2.387/3.840/6.301V.
Conditional voltage-vector nonfundamental ratio3.057/4.659/8.464%;
not author measured THD, nor phase-current THD.

Conditional native differential voltage-port witness: fixed2000rpm
(p2 electrical66.667Hz), linear voltage vector magnitude100/sqrt(3)
with15° load angle, prescribed ideal carrier midpoint vector vs
25kHz held midpoint request for4 carrier periods. Wrong 100kHz-update
comparison is deliberately separate, not author control. Use source R/L
and existing native PMSM stationary voltage hold. Difference of two native
paths at same dummy flux, inertia cancels affine back EMF; independently
exact linear differential dq plus stationary-input rotation matrix
series, second dummy flux/inertia check confirms cancellation. This is
open-loop differential error, not absolute current, feedback PI, switching
waveform, conduction/iron loss, source motor torque or hardware.

7 conditions, 31,500 average carrier holds, max independent local current
error8.053e−14A, affine cancellation max1.58e−16A. Final period conditional
differential current RMS: no omission0.000213A; 5/10/20% dual
0.33125/0.54873/0.76418A; P=1 fitted12.152% 0.58793A; literal-first5%
0.17280A (upper pulse omission missing); wrong per-PWM-update5% 0.32703A.
Do not infer author current response or optimal power from this comparison.
No scientific/hardware acceptance.

Publication checks both destination paths before source access, uses
same-parent staged files, receipt last no overwrite; ordinary collision
cleanup retains competing files. No crash-atomic/adversarial-directory
guarantee.
