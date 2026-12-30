# He Fig6 voltage compensation display and composite identifiability

Existing DOI 10.3390/s26031072, exact public CC BY 4.0 VOR 23 pages,
3,526,564 bytes SHA256 f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e.
Original Fig6 embedded xref47 on printed page10, exact PNG and decoded RGB
pinned, no image redistribution. Source explicitly describes 1e−7 s and
1e−4 s simulation step conditions, not raw hardware traces. This distinct
gate calibrates the source figure, not the prior synthetic Eq12 checks or
Table4 rank experiment.

Let a=td+ton, b=toff, D=Vce+Vd. For a fixed nonzero phase sign vector s,
Eq10–12 use Gamma=(b−a)s/2 ± (a+b)/2 in the two halves. The common term
cancels by neutral projection; the phase voltage error is
K*(s−mean(s)), K=Vdc*(b−a)/(2Tpwm)−D/2. Two possible phase-A magnitude
levels 2|K|/3 and 4|K|/3 follow for the six sign sectors. Fig6 does not
include the corresponding current polarities, so only |K| is inferred,
not signed K. Simultaneous level-interval fit across both fine magenta
and coarse black traces yields |K| 7.0625–7.693966 V under narrow ±2px
axis/ink guards and 6.8125–7.96875 V under wide ±4px. These are
display-compatible calibration bands, never physical confidence bounds.
No original device values, switching edges or sampling clock are inferred.

Lower coarse d-axis staircase support is checked away from axes/legend.
Ten visible horizontal lengths, relative to the separate lower
0.01 s/grid label, imply 0.01658–0.02415 s display intervals. This is
not equal to the stated 1e−4 s simulation step. Unknown plot decimation,
timebase or legend convention may explain it. No conclusion that the
actual sampling implementation or source is wrong; do not align upper
and lower panels or infer hardware ADC timing. Upper and lower grid
scales are separately calibrated (76.8 and 33.4 px per grid).

Compile-free independent algebra: exact neutral-projection formula
and separate collapsed vector agree. The normalized two composite
parameters X=Vdc*(a−b)/Tpwm and D have equal Jacobian columns, rank1
singular values 5.656854/7.11e−16 under the stated scaled matrix.
Only X+D (equivalently K=-0.5*(X+D)) is observable in this test.
Under the conditional a>b,D>0 branch choose K=-7.378233 V. Three distinct
explicit Vdc/timing/drop parameter families share this K. Their example
Tpwm=250 µs is an engineering condition (source hardware Table1 has 4kHz),
NOT a claimed Fig6 simulation PWM period. The 100 µs native hold is
conditional, aligned with the stated coarse simulation step only.
At 500/2000 rpm, existing native fixed-speed PMSM electrical subsystem
uses conditional balanced sign-sector current states (not original
operating trajectory). All 72 family holds agree at the endpoint exactly;
independent analytic rotating-voltage reference residual≤1.72e−11 A.
24 wrong adjacent-sign held-port negative controls produce voltage
difference up to9.837644 V and endpoint current difference0.177830 A,
with independent reference residual≤1.81e−11 A. No actual crossing or
author measurement inferred. Full FFRLS and author voltage data, timing,
hardware, exact simulation parameters and scientific acceptance remain
unverified.

```sh
PYTHONPATH=src:. python -m benchmarks.he_fig6_compensation \
 --pdf /authorized/exact.pdf --output /private/fresh.json
```

Optional PyMuPDF is used only for exact source-image extraction; the
native/structural check and projection do not require it. Exact result
SHA eb32f4d6e58c5facf12f709e3aa2d628d2934d31ddf1f04d51d5e48b2f3c0d7f.
