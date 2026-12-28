# Lan pulse time and readout constraints

Lan, Yang, Shang. Energies 18(16), 4306, DOI 10.3390/en18164306.
Published 13 August 2025. Journal HTML updated 1 September 2026 per the notes.
https://www.mdpi.com/1996-1073/18/16/4306
https://www.mdpi.com/1996-1073/18/16/4306/notes

Process 3 in §2.2 specifies obtaining a q maximum, three pulse pairs and a
filtered average per level. The general text says h=100 µs. Both §2.3 motor
examples specify 200 µs. Fig. 3 shows +U, 0, −U over three intervals h.
Use the previous pulse_train with simultaneous d DC and q injection, pulse
starts at 100,150,200,300,350,400 ms from the approximate Fig. 6 schedule.
The 10 kHz sampling and switching rates are reported in §3, not an ADC phase.
§2.3 lists low-side current measurement and TMS320F28335. §4.2 lists three
filters for the sweep, not a particular pulse filter. No recorded ADC stream,
channel assignment, acquisition timing, analog transfer or window is assumed.
Mean hypothesis following Process 3. Within each pair use the maximum q sample
then the arithmetic mean of three maxima in a voltage group.
Pulse (3). Lq=(U2−U1)h/(I2−I1). Guard the current difference externally.
Conditional pole from independent RL dynamics. Let D0 be the difference of
mean initial q currents between levels. For a known common time t in the
positive hold, p=(U2−U1−R(I2−I1))/(U2−U1−R D0). L=−R t/log(p) is evaluated
by the host only for known unfiltered, simultaneous and matched rising samples.
The initial currents are available in simulation. No ADC policy is inferred.

Technical references. TI SPRUI07 (March 2020) p.320 ETSEL.SOCASEL and §7.3.2.2,
https://www.ti.com/lit/ug/sprui07/sprui07.pdf
TI SPRS439Q (revised August 2022) pp.103–104, 12-bit ADC and simultaneous timing,
https://www.ti.com/lit/ds/symlink/tms320f28335.pdf
At 25 MHz ADCCLK the example timing from trigger to acquisition start is 2.5 clocks,
width (1+ACQ_PS) clocks. The benchmark samples at aperture close, uses ACQ_PS=3,
and assumes no analog settling, jitter or offset. It uses ideal two-shunt A and B,
θ=0, q=(ia+2ib)/√3, 12-bit rounding over ±24 A. These are test choices.
Use a 75 MHz time base and a 3750-count symmetric carrier. Issue the event before
or after a low zero-vector boundary with signed ticks, positive for before.
Assume high sides centered, so the all-low half-window for a given duty triplet
is (1−max duty)T/2. Use the smallest over both motors, d steps and q pulses.
Keep trigger and acquisition on the same side of the boundary, with no blanking.
Actual hardware feasibility would also need switching edges and valid shunt times.

Independent continuous bound. With k=R/L and B(t)=(1−exp(−kt))/R, a reset
sample at lead ε in [0,T] has normalized peak
P(ε)=max(B(h−ε),B(h) exp(−k(T−ε))). A common linear normalized nonnegative
filter cannot increase the peak of proportional records above B(h). Different
phases across levels allow ΔI=U2 P(ε2)−U1 P(ε1). Invert both monotone branches
using intervals. Treat Table 2 displayed Lq values as rounded to 1 µH.
A fixed common pair of trigger phases across motors is a test restriction.
The discrete scan separately includes the small native current carry and ADC rounding.
