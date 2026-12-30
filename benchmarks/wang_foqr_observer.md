# Wang FOQR-ESO: conditional composed observer and stability witness

Existing DOI [10.3390/fractalfract10070491](https://doi.org/10.3390/fractalfract10070491),
Xiaohong Wang, Zhaoqi Zhou, Likai Zheng, Ying Luo, *Fractional-Order
Quasi-Resonant Extended State Observer for Position Error Compensation in PMSM
Sensorless Control*, Fractal Fract. 10 (2026) 491. Exact public publisher
24-page VOR CC BY 4.0, 22,402,669 bytes SHA-256
`6acb9abc8bc68cc23b4fa066c58e9d495fcc9a8343dcaacb8c3d25fb988b2c20`.
Actual generic 20 MiB source import refusal retained; dedicated exact
source identity, no cap change/repacked source. Prior reviewed
`frontier_wang_foqr.py` standalone Eq56 operator/current-port benchmark
and original canonical row are unchanged. Simulation data and code are
request-only; full-precision IRID implementation not available.

Run:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wang_foqr_observer \
  --pdf /authorized/foqr.pdf --output /local/fresh-result.json
```

## Source equations and stability distinctions

Source Eq24–36 and §4 give ωo=1000π rad/s, kr=2e5, IOQR wc=.01ωr,
ωr=6ωhat, μ=1.2. FOQR wc is said to match IOQR bandwidth but the exact
selection/definition is not provided. Explicit conditional matching chooses
standalone |R(jω)| relative to |R(jωr)| crossings at −3.01 dB and matches
their total angular-frequency span. At 300/600/2000 rpm this yields wc
32.3131/74.2360/314.8247 numerically and spans 15.0796/30.1593/100.5310
rad/s. This is a declared numerical convention, not hidden author wc;
source fractional damping units and actual implementation remain open.
Opposed branch uses same numerical wc as IOQR, not dimensionally equated.
Include 5% detuned resonance and Tustin/prewarped IOQR comparator;
prewarp was not asserted by author.

Source Eq31 denominator Δ(s)=s+α1+G2(s)+R(s), G2=(α2*s+α3)/s².
Isolated nominal ESO and QR stability do **not by themselves prove
coupled stability**. Integer degeneration (Eq30, source gains) gives
polynomial (s+ωo)^3*(s²+2wc*s+ωr²)+2kr*wc*s³.
Independent normalized five-state matrix agrees with polynomial poles to
<7e−12 s−1 at nominal conditions. At 300/600 rpm, maximum real parts
+10.468/+24.135 s−1; 2000 rpm −1431.752 s−1. Numerator at the two
unstable poles is nonzero (scaled min 0.00446/0.06515), so not a simple
pole cancellation. This is an arithmetic feedback counterexample for
the literal zero-initial-state equations with stated numerical gains,
not evidence that the actual author implementation was unstable.

For the conditional μ=6/5 matching branch, substitute s=ωo*v^5,
s^μ=ωo^μ*v^6 in the full fractional characteristic. Check 27th-degree
normalized polynomial and commensurate order 1/5 sector |arg(v)|>18°.
Min arguments 17.84983°,17.80280°,22.03644°; two sector violations each
at 300/600 rpm, none at 2000. Scaled noncancelling numerators at violating
roots ~.00273/.05247. Root residual ≤1.15e−12 in these branches.
This is conditional on the matched wc convention and literal source
zero-initial-state transfer, not general stability proof or verified
firmware. Formal continuous gains for invalid branches are **not**
stable frequency responses.

Printed Eq56 q(z)=N/D composition:
R(z)=2kr*wc*sin(μπ/2)*N*D/[N²+a*N*D+ωr^(2μ)*D²].
This has up to 10th order, checked by independent factors N−qi*D for
the two quadratic q roots. It is a calculation from the printed rounded
coefficients, **not** a reconstruction of full-precision source IRID.
Nominal FOQR matched isolated/coupled discrete radius pairs at the three
speeds: 1.035821/1.035730, 1.012980/1.014810, .966983/.967143.
Tustin IOQR isolated branch radii .999529/.999060/.996939 but coupled
1.000711/1.002045/.938021. Explicit Euler old-state nominal ESO update
is the chosen conditional digital realization; source actual ESO update
timing is not stated. Independent DFII state matrix and multiplied
closed-loop characteristic roots agree within 2e−4 (worst high-order
root matching difference ~1.82e−4, all reject margins larger for
the literal FOQR low-speed branches). Difference to author figures
cannot be resolved without original code/coefficient precision.

## Native observer-only conditions

Before any observer replay check isolated and coupled discrete pole radii
<1. Retain all 21 speed/branch cases (3×7); 12 low-speed resonant branches
rejected with no observer metrics. Continuous diagnostics above agree
with these specific discrete pass/fail groupings, not used as a replacement
for the discrete gate. Plant current traces use existing OEAL PMSM/RK4 and
Clarke/Park, exact source Table1 R1.875Ω, L4.4mH, ψ.0733Wb, p=4, 16kHz
sample/duty context and 300/600/2000 rpm fixed mechanical speed.
3×3200 stationary native voltage holds (4 RK4 substeps each), independent
exact rotating-EMF stationary hold integration max2.82e−10 A.
Initial current 0/2 A, fixed known preliminary frame offset +10°,
source's source Eq7/8 local angle formula with source-positive speeds.
**Not** actual rated load, flux observer, PLL, speed/current control,
unknown DC bus/hardware, or original deadtime model. Command equilibrium
voltage; subtract synthetic γ/δ sixth harmonics .45cos/.22sin V
starting 0.1 s to provide a disturbance comparator (not the author's
load transient). Actual source deadtime 2 µs but unknown effective
harmonic magnitude/phase; no inference from deadtime to injected voltage.
Current and commanded voltage at sample start enter observer; rotating
stationary hold plus discrete observer timing introduce boundary residuals.
Source actual ADC/duty/observer epochs not inferred.

All accepted observers use same conditional current trace per speed; two
axes separately evaluated with old-state ESO update, sampled current error
and digital resonant branch, independently direct input/output history
versus DFII state matrix. 9 accepted paired-axis cases ×3200=28,800
observer ticks; max history/state discrepancy <8.24e−10 A in normalized
states. Tail 800 ticks (0.05s, integer sixth harmonic cycles);
zero denominator skipped and local arctangent/atan2 quadrant counts
retained, no full angle tracking control. BEMF error relative to
declared fixed frame true BEMF, not author recorded trace.

At 2000 rpm, sixth harmonic BEMF gamma amplitude ESO .39628 V,
IOQR Tustin .01630 V, prewarp .01259 V, matched FOQR .12274 V,
equal-numeric-wc FOQR .28732 V. FOQR improves over ESO but is worse than
IOQR in this one conditional finite-precision interpretation.
IOQR detuned .05262 V; FOQR detuned .12492 V. Angle RMS for 2000 rpm
ESO 1.62577°, IOQR Tustin 1.60455°, matched FOQR 1.60656°; angle bias
due to conditional input/epoch and fixed frame not actual physical
sensorless performance. Predicting less harmonic leakage at one
frequency does not guarantee global accuracy. Source figures compare
actual load and speed changes; no full original/hardware reproduction,
no actual source current, ADC, angle or voltage traces available.
No scientific or hardware acceptance and no new DOI.
