# Kim/Han single-shunt source timing display and conditional multi-carrier model

Existing DOI 10.3390/electronics15163510, exact publisher CC BY4 VOR,
21 pages, 9,045,336 bytes, SHA256
345fd38cb15071fea865b29f75afbd8cddc6a41247f23628bcaf595796604d3b.
This complements the prior Kim one-carrier voltage/aperture benchmark rather
than rerunning it. Exact local source PDF, full page 17/19 RGB render at
PyMuPDF 3x (1786×2526×3) hashes respectively
d8625b6a1ed09fb4eb52d38c645cfb3586325d6bd4ed1aecfaf791d109b9a9b8 and
93855bf7d6a65b4175bae4afef3ed5ddaea736113928eb6f621ec4c851e097fb.
No source PDF, image, reconstructed waveform or author code bundled.

## New actual source display evidence

Figs19/20/23 report actual 90 rpm, 50V injection and Fs=5kHz.
Conventional PVI4 half load, proposed PVI2 and RVI3 rated load. These
are **different load and injection-frequency conditions**, not directly
controlled A/B trials. Fig22/24 label ±2.3Nm rated load. Source Table3
2.97Arms, 300V, 5kHz, Td=.7µs, Tmin7µs, 4 pole pairs, R=.9Ω,
Ld9.4mH, Lq18.1mH, flux .183Wb, MCU TMS320F28377S. No original digital
current sample or gate timing log, exact ADC aperture/schedule, PLL
gains, baseline load/Id trajectory or raw source records.

In displayed short staircase portion, manually choose ten plateau-center
columns each, detect magenta colored pixels with explicit channel contrast,
retain yellow color support separately (a missing yellow row is unresolved
overlap, not zero error). Between adjacent plateau centers detect midpoint
crossing where >=4px different levels; one RVI transition differs merely
1.5px and is unresolved (null). ±2px endpoint and 200µs printed arrow
calibration [28,33]px PVI, [61,69]px RVI; all resolved adjacent intervals
contain 200µs; all resolved repeated-pattern intervals contain 800/400/600µs.
This confirms displayed staircase repetition consistency only, not actual
ADC switch-event timing, ADC count, unmeasured jitter, or raw source replay.

Separately selected blue Ia_Err long display portions exclude source labels,
use the printed .8A scale aperture [12,16]px PVI/[12,17]px RVI, zero
line center ± and stroke extension combined ±3px. Source rendered error
peak display bounds .60–1.20A (Fig19), .15–.60A (Fig20), .188–.667A (Fig23).
These refer to selected visible pixels, not measured RMS, confidence bounds,
or complete trace extrema. The RVI figure overlays different time axes for
zoom and longer trace; no alignment of blue samples to zoom samples inferred.

## Independent conditional native multi-carrier model

15 runs of 834 periods (166.8ms at source electrical6Hz), continuing state
instead of isolated previous single-period resets. Actual OEAL PMSM
fixed-speed electrical derivative/RK4 and prior comparator/half-schedule
are reused; independent 5×5 augmented linear system exponential Taylor
series (state/id/iq/cosθ/sinθ/constant; local last series term guard),
same-input per-hold reference, no SciPy requirement or new solver.
118,428 native split holds,12,510 periods, zero guard stops, max independent
local reference error 1.016e−14A; volt-second identity separately checked.
No real dead-time voltage switch model; Td used only to check assumed ADC
aperture. Target fundamental feed-forward under id=0 and source constant
speed, no speed/current PI or sensorless control, no independent hardware.

Two initial Iq definitions: assume torque2.3Nm rated /1.15 half given Fig22/24,
use id=0 and Kt=1.5 p flux; alternative electrical current magnitude
sqrt(2)*2.97 times load fraction (not identical load). The latter PVI2/RVI3
crosses numeric dq-vector threshold sqrt(2)*2.97 for 715/442 periods,
not measured RMS overload. Conditional doubled threshold stops only when
exceeded, not claimed device limit. Opposite source load fraction control
runs are additional counterfactuals, not source measured conditions.

PVI square ±50V estimated d-axis with ideal true rotor orientation:
two equal-polarity periods for conventional Fs/4 and one for proposed Fs/2.
Source MVI sector-selection/voltage modification details unavailable:
explicit candidate choose adjacent voltage sector, conventional measurement
command minimum-clamp two active duty coefficients, keep residual compensation
to conserve full carrier voltage; proposed Eq7/8 candidate use the fundamental
command sector minimum active dwells, place HF in compensation interval.
Neither is identified author MVI. RVI uses prior dimensional Eq14 candidate
and source 60/180/300-degree sequence, Eq11/12. Both comparator conventions
retained (above/inverted threshold vs below); actual source not selected.
ADC1µs or3µs engineering splits, offset source-style or no offset. Last
counterfactual changes both ADC and offset for proposed methods, cannot
attribute any difference to one alone. Sampling windows checked before
reconstruction; two DC-link current samples mixed with KCL solve. Each
carrier compare phase-A reconstructed vs midpoint and second sample true
phase A, plus previous-reconstruction-vs-current-midpoint stale epoch and
same aligned carrier-to-carrier increment errors. No author Eq5/PLL angle
reproduction or claim one epoch is actual source plotting epoch.

At source load torque assumptions, ADC1µs below:
* PVI4 midpoint .597578A (slightly below displayed .60 lower), later .316565,
  stale .739875 (overlaps numerical display range).
* PVI2 midpoint .165171 (inside .15–.60), later .060094 (below), stale1.13793
  (above). Crossed-load half PVI2 midpoint .158688; crossed-load rated PVI4
  .598811; these are conditional, not author's source-matched data.
* RVI3 midpoint1.04203 (above .188–.667), later .622802 (inside), stale .636323.
  Alternate comparator midpoint .963455 (above), later .099846 (below).
  Source error display alone cannot identify actual sample reference epoch.
* Record all rows and numeric peak interval compatibility only for matching
  nominal load fractions, not crossed-load alternatives. Different current
  initialization assumptions, source display portion length and model epoch
  mean even a numerical overlap does not establish equality, author timing,
  author performance, or hardware/complete scientific acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.kim_carrier_sequence \
  --pdf /authorized/source.pdf --output /local/result.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.kim_carrier_sequence \
  --pdf /authorized/source.pdf --pages /authorized/decoded-pages --output /local/repeat.json
```
Optional pages directory contains page-17.rgb/page-19.rgb exact locally
rendered bytes, verified independently against fixed PDF and page hash.
This permits true minimal interpreter without PyMuPDF. Source-free tests
skip exact PDF check explicitly. No distribution of raw source or images.
