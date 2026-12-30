# Yuan PIN Fig12 source speed aperture and conditional native response

Accepted manuscript, [DOI 10.1109/TIE.2025.3567673](https://doi.org/10.1109/TIE.2025.3567673).
Institutional repository [exact PDF](https://ira.lib.polyu.edu.hk/bitstream/10397/118336/1/Yuan_High_Damped_Digital.pdf),
11 pages, 7,503,018 bytes, SHA-256
`57f002de7fcaef7a4af2ee404d61f52983da3fe3e3e0b579d5a6f98e80c028e5`.
Redistribution rights not asserted; use the operator-local original. No author
raw dataset, gain release, actual bus or original motor/load/switching time
series. Existing 96 conditional cases in ab8_yuan_speed_epoch remain intact.
The new actual source measurement gate does not claim original hardware or
full scientific reproduction.

Inspect the accepted PDF page 9 exact 200dpi 1700×2200 RGB raster, SHA-256
`b954d0eee451a965b8b4f54fe764a4adb1f3473a6f882914e588a44f5f8924fa`.
Figure 12 x major grid is 100 ms/div, 63.5 pixels/div. Isolate red measured
speed ink using 4 brightness difference thresholds; reject columns with more
than four pixels vertical color extent, no filling missing columns. Use
pre-step median, observed early peak, and the first visible crossings of 10%
and 90% of their difference. This is a peak-relative source display measure,
not a command step or physical 400→900 settling. Guard the thresholds and
pixel positions separately (primary 1px), and X calibration ±1 pixel/div.
Method4 nominal 122.8346ms; primary 85.271–169.600ms, with broader 2px guard
unresolved rather than forced. Method1/2/3 nominal 122.835/135.433/121.260ms.
Previous synthetic 100ms ramp is not excluded by this uncertainty. The visible
actual speed rises to a peak then falls; the nominal 400→900rpm text describes
the load machine command step.

Figure12 highlighted x435:520 current plot, compare blue q and orange d
visible absolute deviations from the pre-step median. Conditional 1A/div
grid interpretation at 5.3±0.5 px/div, with aggregate ±4px source guard.
Method4 d 1.89655–3.95833 A, q 1.37931–3.33333 A. Not a raw waveform,
guaranteed hidden extrema, exact scale convention, or synchronized RMS.

New conditional native test uses the observed Method4 nominal 10–90%
width divided by 0.8 and rounds to the existing controller clock: 153.5ms
linear 400→900rpm ramp. This is not a reconstruction of unknown author
speed trace. Use current ref d=0, q=3A and severe controller mismatch
R×2, L×1.5, flux×1.5 from the source. Ts100us, Rs .6Ω, L1.8mH,
PM flux .15Wb, four pole pairs. Unknown Fig12 controller beta and actual bus
remain hypotheses: beta .37 and .64 from other reported tests, bus 240V
from previous conditional benchmark. Two synchronized angle branches and
one stale-angle negative. Reuse existing compiler, stationary-held native
PMSM, exact independent quadrature and residue implementation; no new solver.

Three actual 1935-period trials, 5805 total, zero clipping. Native peak
d errors .001001/.000358/.113804 A and q .008499/.004802/.002647 A:
all lower than the visible source conditional envelope. Retain this
failed source match; no author error or correction assertion. Independent
native/reference trajectory local differences <2.77e-11A, global <4.82e-12A.
The model does not reproduce the source oscillation merely by matching the
displayed speed rise width; real source input, clock, actual speed waveform,
parameter variability, deadtime and controller port/gains still needed.
Full per-row deterministic digest and sparse actual native points only.

Table II of the same accepted PDF prints 16 settling times of 1–2.7µs,
all below Ts=100µs; the nearby Fig10 labels ms. Retain literal units rather
than silently convert. This cannot establish sample-level settling without
author timing/instrument semantics. Fig10 caption first four Lc/L=1.5,
second .67, whereas prose first discusses reduced and then increased
inductance; controller-vs-physical convention needs confirmation, not
an author error accusation.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.yuan_source_speed_ramp \
  --source-pdf /authorized/local/yuan.pdf --out outputs/yuan-source-ramp
OEAL_YUAN_SOURCE_PDF=/authorized/local/yuan.pdf \
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_yuan_source_speed_ramp.py -v
```
