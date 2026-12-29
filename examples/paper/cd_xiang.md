# Xiang et al., Electronics 15(12) 2722, 19 June 2026

https://www.mdpi.com/2079-9292/15/12/2722
DOI 10.3390/electronics15122722. Independent transcription and test notes.
§3.1 Eqs5–8. A sinusoidal d-axis voltage is injected. Isolating the RL
terms in Eq6 gives u_eff=u_d+ωLq iq. Use Z=U/I, R=Re Z, Ld=Im Z/(2πf).
Eqs9–10 use a common projection factor. This cancellation needs a nonzero
projection, consistent phase and valid coupling compensation.
§3 Eqs11–14. The monitor retains the negative-exponential bin, positive sine
and one-argument phase interpretation, limited to this feedback drive.
§4 Eqs17–25. The synthetic standstill training uses i_d>0, θ=0, i_q=0.
Use mean adjacent slopes on the final six samples and fit residual voltage.
Train five tanh units with a linear output by Adam, 4000 iterations, step .01.
The 20 synthetic training inputs and a separate .02 A-start test set are
logarithmic. Seed, exact currents, offset removal, odd extension, the actual
inverter and all learned weights here are independent. Use ΔT=T Δu/Udc.
§5.1 Table 1 gives R=2 Ω, Ld=Lq=1.2 mH, ψ=1.2 Wb, p=4 and J=2.8e−6.
The reported simulation uses 1000 samples. §5.2 tests 5 V, 200 Hz,
10 kHz sampling with 20000 points at 300 rpm. The raw training points,
weights and observer implementation are unavailable. Data are on request.
Independent ZOH. In the stationary frame i1=a i0+b u+EMF with
a=exp(−RT/L), b=(1−a)/R. After projecting onto the estimated starting
d-axis and extracting the injection bin, assume no EMF in that bin.
Then DFT(i1 projected at θ0)/I = a + b U/I. Recover b from imaginary
parts, a from real parts. A varying angle error can invalidate the assumption.
Independent observer. A stationary-frame voltage balance estimates EMF from
the known base voltage and two samples. Low-pass filter the estimate then use
a phase tracker to orient the next PI command. The separate feedforward voltage
uses a known filter phase/amplitude correction. This is a synthetic observer,
not the reported SMO. Real rotor angle never enters feedback after initialization.
Hidden Eq23. h=tanh(w i+b). The scalar host uses the fitted weights.
Approximation. For the arithmetic-only replay divide the argument by 64,
use x/(1+x²/(3+x²/(5+...))) through denominator 19 and six doublings
2h/(1+h²). Check against NumPy tanh across the actual calibration range.
Output Eq24. O=Σ W_j h_j + b_o. All biases are fitted on the training rows.
Voltage Eq25. ΔT=T_s Δu/Udc. Extend the network as an odd function
after subtracting its zero output. Compare direct and recovered phase laws.

Independent check of the coordinate transfer. For identical odd phase drop
D and balanced currents (x,−x/2,−x/2), the Clarke d component at θ=0 is
F(x)=2(D(x)+D(x/2))/3. Thus D can be recovered by substituting
D(x)=1.5 F(x)−D(x/2) repeatedly. Here use 16 terms, D(x/65536)=0,
with synthetic extrapolation below .01 A. This is an independent test of
the zero-sequence assumption in Eqs15–17, specific to the chosen inverter.
Sensor sensitivity. Compare quantized and ideal current. A command generated
from the current sample can be delayed by 20 μs. The preceding command then
occupies the first fifth of the next interval. Weight the two references
by dwell for the observer. The exact current reference in the audit uses
the two stationary holds in sequence. No publisher timing is inferred.
