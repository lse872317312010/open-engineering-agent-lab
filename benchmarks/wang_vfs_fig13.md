# Wang VFS Fig13 traditional predictor source gate

Original fixed24 DOI [10.3390/wevj14030064](https://doi.org/10.3390/wevj14030064),
Wang et al., Variable Switching Frequency Deadbeat Predictive Current
Control for PMSM with High-Speed and Low-Carrier Ratio, WEVJ 14(3),64
(2023). Exact peer-reviewed publisher CC BY4 VOR, 18 pages, 17,731,277B,
SHA256 3b61ef19b226a8c0eee42d05bcf25294a0c92ad8172b8d94fff0e783a90883f5.
Exact operator-local page 3/14 RGB PyMuPDF 3× render 1786×2526×3 SHA:
a47f7190d9bc5de10338184acf7f9f746fb7b5d2c4cd3307d6bed531e25ea086;
17a68bc8be8c7ccb445ba8208e7f0fe8b2413d14c1254ea6aad6fab04fc5fb20.
No source PDF/image or reconstructed waveform distributed. Prior Fig18
switch-display and source-conditioned stationary Eq12/13 old native benchmark
remain unchanged. New actual Fig13 dq source plateaus and traditional source
dq Eq5/6 recurrence, not another generic modulation sweep.

## Exact source evidence and dimensional gate

Page3 Eq1 physical q cross coefficient −ω and Eq6 inverse q voltage
+ωL id; page3 printed Eq5 q coefficient +Tω id and permanent-magnet
term −Tωψ missing division by L. Typed source Eq5 literal compiler
rejects addition/subtraction inconsistent dimensions. Retain three separate
traditional predictors: literal numeric stress only (not a dimensionally
admitted model), restoring only missing /L while keeping cross-plus, and
linearizing Eq1 with /L and cross-minus. At 1A id, cross_plus vs cross_minus
differ 2Tω≈.335103A in q one-step prediction. Eq6 physically consistent
inverse applied identically in all three, no hidden repair, never claim
author firmware implemented the printed Eq5 literal. Earlier Eq12/13
stationary same-angle and future-angle hypotheses reused exactly.

Source Table1 R=.38Ω, L=3.2mH, flux=.145Wb, p=2, rated voltage540V
and current number19.3A. Experimental text explicit 8000rpm, 5kHz PWM,
100µs control (two updates per carrier), q steps0→2→4A, d reference0,
both Fig13 methods conventional modulation. Carrier ratio 5kHz/266.667Hz
=18.75, control angle advance9.6 electrical degrees. Rated voltage is
not verified DC-link; use 540V conditional proxy and separately 300V
limited branch, not inference of actual author bus or overmodulation.

Fig13 selected steady teal ink rectangles for each dq plateau, excluding
source labels and inset. Median of visible ink rows is a display center
only; conservative display extent includes ±2px zero and stroke, 13..13.6
px/A axis scale. Conventional q centers .564/2.669/5.226A, d
.902/1.278/1.729A; improved q .414/2.218/4.173A, d .301/.602/.902A.
Conventional q 4A visible envelope4.007..6.5A, supports positive tracking
error; source prose tracking difference magnitudes ~1/1.4A retained.
No source raw averages, RMS, statistical intervals, or real error curves
reconstructed. Improved d display interval still permits nonzero ink,
so "basically no tracking error" in prose is not interpreted as exact zero.

Figure header left 2,500,001 samples at 800ns would span2s contiguous,
right 1,250,001 at 800ns spans1s, while both plots print 200ms/div
×10=2s. The visually marked q-reference transitions at approximately
2 and6 divisions support conditional 0.4/1.2s boundaries (2s total) or
right half duration0.2/.6s (1s total). The source cannot identify right
exact plot duration. No actual control sample timing recovered from the
scope's 800ns analog header.

## Conditional switched model

Native OEAL average_svpwm linear circle limiter, conventional switching
half-carriers from existing wang_pwm_split.half_wave, actual RK4 electric
projection at each half-carrier switch segment, independent exact stationary
complex RL with rotating PM EMF, same-input local error. Fixed prescribed
8000rpm, no speed control or mechanical load, inertia inert, no hardware
deadtime/gain/temperature fit. One 100µs command FIFO: sample at start,
compute next request, latch only on next half; initial held voltage seed
chosen from exact zero-current stationary hold, not author startup.
Reference step times conditional as above, no future measured current.
Traditional dq predictors use current-frame held voltage; inverse Park
issue at k (unadvanced), k+1, k+1.5 midpoint candidate as separate physical
Eq1 branches. Eq12/13 branch same-angle uses target rotated at k with
same increment for both periods; future uses target at k+2 and next
rotating EMF difference. No source proof of which angle convention was
implemented. Guard first endpoint with norm>published numeric19.3, not a
device overcurrent claim or known RMS/peak convention; preserve clipped
tick count and stopped prefix, no source numerical comparison for 300V
counterfactual or stopped prefix. Numeric stress against Eq5 literal is
not an accepted controller. No author-error conclusion.

Each plateau reports sample means and extent on its latter half, not
source screenshot time-average or RMS. Compare only numerical inclusion
in selected source visible aperture, not statistical confidence,
conformance or full scientific acceptance. Native model has neither
author analog filter nor ADC sampling phase identification. Actual
experimental bus, exact PWM latch/angle epoch, source controller code and
raw measured dq currents remain unknown. No Simulink or independent
hardware validation.

Run:
    PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wang_vfs_fig13 --pdf /authorized/source.pdf --output /local/result.json

Optional --pages /authorized/source-render-pages has exact local raw RGB
page-3.rgb/page-14.rgb, enabling actual minimal replay without PyMuPDF.
Source-free tests skip exact original display only. No raw redistribution.
