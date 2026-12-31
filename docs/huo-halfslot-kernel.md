# Huo single-sample double-update: conditional signed hold kernel

DOI10.15938/j.emc.2024.09.014. Historical exact paper SHA
840e691c5528b51bad8f3c7c7fba9cc621bf63cf60fad1a6a0a417584c0234a9.
Current original PDF not available or re-read; prior pinned reviewed
Fig8/11/12 diagnostics and Eq7/8 source transcription only. Source reported
single-sample two updates per carrier, Ts50µs, source simulation labels
653/821/1370Hz and experimental712/1250Hz. No exact PWM latch/issue
phase confirmed. No prior lifted R/L/PI/increment sweeps or source display
replay, no source artwork/measurements or hardware.

Distinct pure conditional actuation transport mechanism: let T=50µs,
H=T/2, x[k]=exp(jωkT), two stationary scalar held commands a*x[k] and
b*x[k] from kT+d to kT+d+H to kT+d+T, respectively. **Equal half slots
and d are hypotheses**, not actual source first-match PWM edge/latch
semantics. True first-issue delay unknown. Illustrate d=0 and25µs only;
arbitrary fixed d translates phase by −ωd. No actual d bound. Floquet
baseband/image coefficient for n at ω_n=ω+2πn/T:
sinc(ω_n H/2) exp[−jω_n(d+H/2)] (a+b exp[−jω_n H])/2.
Independent integral of each interval's exponential confirms every
coefficient (n=−2,−1,0,1,2, 5 source frequencies, 2 issue-delay examples,
5 slot branches). These are mathematical command-envelope images, not
measured switching spectra or predicted motor current.

For nonnegative real a,b with a+b=2 (unit DC average), the two
fundamental phasors differ by ωH<π in reviewed baseband. The angle
lies between −ω(d+1.5H) and −ω(d+.5H); magnitude lies between
sinc(ωT/2) and sinc(ωH/2). Proof: positive weighted combination of two
unit phasors has angle in their shorter arc, and magnitude squared
minimized at equal weights. This is a restricted class, not a bound on
all reconstructed feedback. For a=3,b=−1 the unit DC average remains,
but phase escapes the nonnegative interval. No command limit or
actual source gain inferred. Equal slots a=b=1 reduce exactly to
ordinary one-sample one-held 50µs ZOH, so increasing update events
alone without new command information does not reduce its lag.

Synthetic ideal sinusoid advance b=exp(jωH), a=1, creates 25µs hold
fundamental and cancels odd n=±1 images about20kHz under this exact
single-frequency hypothesis. This uses future sinusoid phase knowledge,
not an identified causal observer for arbitrary motor feedback and
not Huo's actual reconstructor. At1250 and1370Hz, d=0 nonnegative phase
intervals [−16.875,−5.625] and[−18.495,−6.165]degrees; ordinary ZOH
−11.25/−12.33degrees, hypothetical advance −5.625/−6.165degrees,
difference5.625/6.165degrees. These transport phases are **not**
closed-loop phase, gain/phase margin, or a 1250/1370Hz bandwidth
explanation. e.g. d=25µs adds another −11.25/−12.33degrees.
Zero-order hold magnitudes remain near unity at these frequencies,
no -3dB inference. Source first-match rule can make actual effective
voltage segments differ from these ideal half-slot intervals; actual
sampling-to-first-actuation, reconstruction weights, PWM schedule,
voltage limits and R/L/PI unknown. No universal phase bound or native
closed-loop/hardware acceptance.

```sh
PYTHONPATH=src:. python -m benchmarks.huo_halfslot_kernel --output /private/fresh.json
# --verify-only validates exact existing aggregate.
```
