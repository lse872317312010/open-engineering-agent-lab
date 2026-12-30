# Zmood/Holmes Table II three-phase switched R-L condition (classic 4.2)

Paper: [DOI 10.1109/TPEL.2003.810852](https://doi.org/10.1109/TPEL.2003.810852),
IEEE TPEL 18(3), pp. 814–822. Exact PDF SHA-256
`b3bd83b4040d0365fec30c6e0639ee3ff6f18f476f517ad80fe70dc6a874221d`.
Table II and Fig.16 on printed p.821 (PDF page 8). This is a new condition
relative to the previous Table I **single-phase**, average-voltage and Bode
audits; it is not an exact recreation of the original switching experiment.

Table II specifies each phase R=0.5 ohm, L=7 mH, DC link 580 V,
fundamental 50 Hz and switching frequency 5 kHz. Fig.16 shows the
conventional stationary PI on this R-L load and finite tracking lag/error.
The displayed reference is approximately 6 A peak (read from plot, not
specified numerical setpoint). A coarse visual check at 150 dpi: axes
x=[179,530] span 20 ms, y=[359,695] span 16 A; descending zero crossing
reference near x=360, output grey band near x=373. The display indicates
positive lag on the order of a fraction to one ms; line overlap/ripple
prevent exact numerical extraction, so no fitted target or pass threshold.
The visible output ripple band is materially wider than the nominal
centered-SVPWM result; actual carrier modulation/sample phase and
measurement transfer are not given. Fig.17 is induction motor, not R-L;
its parameters and experimental raw traces are missing. No transfer of
Fig.17 hardware claims.

The conditional fixture assumes a balanced isolated-neutral load, ideal
two-level bridge, centered duty pulses via existing OEAL average_svpwm,
start-of-period sampling and 0/1 tick command delay. Each exact switching
edge partitions the 200-us PWM period; OEAL native RK4 substeps <=20 us
integrate alpha-beta R-L currents. Independent abc closed-form exponential
recurrence uses actual phase-neutral segment voltages. Per-period dwell
mean is checked against OEAL limited average voltage. A stationary PI
uses existing native CurrentPIState/step, no rotating coordinates.
PR uses existing compiled classic_zmood component four 50-us held-error
substeps per control tick, old-state output, source Eq.7 factor two,
scaled explicitly to the assumed proportional gain and Ki/Kp=100/s
(Table I ratio only, **not Table II identified gains**). PR state and
output compared with an independent complex exact-hold recurrence.
PR voltage limiting has no anti-windup in this conditional fixture;
the native PI includes its stated back-calculation. Neither is an
assertion about the original DSP implementation. Gains 10/20/58 V/A
are predeclared hypotheses, not optimized to Fig.16; 58 is 0.1*580 V,
a transfer of a Table I normalized gain, not a reported Table II gain.

15 cases, each 1000 controller ticks; 214290 RK4 substeps. Independent
native abc max difference 7.34e-13 A; mean dwell voltage mismatch
1.14e-13 V; PR state max 9.27e-14 A. In the 10 V/A nominal 50-Hz
case PI fundamental error=1.279 A, lag=0.676 ms, PR fundamental
error about 1e-8 A. This matches only the qualitative Fig.16 finite-PI
lag statement. PR continuous waveform RMS tracking error remains
0.0402 A despite almost zero sampled fundamental error; the
average-voltage variant hides most switching ripple (residual peak
to peak 0.0061 A vs switched 0.1869 A). At 55 Hz PR detuning gives
0.460 A fundamental error. At 58 V/A/one-tick delay, PR fundamental
error still 0.0122 A, but waveform RMS error 6.315 A and residual
peak-to-peak 20.488 A with 994 clipped ticks. This negative case
shows why a source statement about zero steady-state fundamental
cannot certify all waveform, delay or actuator constraints.
PI at the same gain/delay also clips 994 ticks and exhibits 5.898 A
waveform RMS error. All metrics use final 40 ms; phasor is uniform
5-kHz least squares and waveform RMS uses actual interval weights
(left-endpoint samples). Residual includes nonfundamental distortion,
not solely switching ripple. No real hardware, original plot numerical
acceptance, motor parameter inference, or safety claim.

Reproduce with an independently authorized exact PDF:

```sh
PYTHONPATH=src:. python -m benchmarks.classic_zmood_switched_rl \
  --source-pdf "$OEAL_ZMOOD_PDF" --out zmood-switched-rl.json
OEAL_ZMOOD_PDF="$OEAL_ZMOOD_PDF" PYTHONPATH=src:. python -m unittest \
  discover -s tests -p test_classic_zmood_switched_rl.py
```

Source binary is not distributed with the adapter. Absent author
three-phase gains, carrier/update and sensor setup, raw Fig.16/17
current/reference/voltage records, and induction-machine parameters,
publication and independent hardware gates remain open.
