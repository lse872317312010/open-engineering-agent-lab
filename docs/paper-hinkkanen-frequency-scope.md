# Hinkkanen: conditional 100 Hz complex tracking identity

This adds a nominal, ideal fixed-speed SyRM diagnostic to the reviewed Eq. 24/32
transcription (DOI 10.1109/TIA.2015.2495288), without replaying the prior 321-sample
steps, saturation checks or 100,000-point pole grid. No new original source PDF
was acquired; the previously reviewed transcription, not a new VOR verification,
is the pinned source. For the source design pole beta, Eq. 32 predicts diagonal
complex gain (1-beta)/(z*(z-beta)), with z=exp(j*2*pi/20) at 100 Hz and 0.5 ms.
This is not a continuous -3 dB or open-loop bandwidth measurement.

A separate stationary-flux DOP853 basis provides F,G. Solve the complex balance
of current, old sum and old command, independently of the generated controller.
Use the real steady state at tick zero for each orthogonal 1 A peak reference,
run 20 coherent ticks through the existing compiler and fixed-speed native
electrical RK4 (64 substeps), then calculate direct complex demodulation and
periodic closure by units. No transient convergence or stability is inferred
from this deliberate initialization. The old-angle negative rotates the applied
prior voltage relative to the controller's memory, and is a distinct hypothetical
timing fault. The prior endpoint hypothesis uses Euler F and lossless G, not
identified author implementation; all controller ratings remain those reviewed.
Reported commands are sampled under an unlimited ideal hold, not PWM duty,
source DC voltage or measured waveform.

The 100 Hz target is approximately 0.213844-j0.677040 A/A, including two sample
delay. Cross-axis maxima at this one operating point: D4 equations approximately
2.58e-10 A/A, D4 rounded table .002313, D2 equations 1.013086, D2 rounded table
1.708149, prior endpoint hypothesis 1.708937, D4 old angle 6.032747. Thus resolving
the Appendix B discrepancy by the post hoc endpoint approximation does not imply
exact source Eq. 32 tracking on the nominal exact stationary hold. This is a
bounded conditional model result, not evidence of an author error, source
frequency response, general stability, source bench identity or hardware
acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.hinkkanen_frequency_scope output.json
```

Output requires a new filename; no existing artifacts change.
