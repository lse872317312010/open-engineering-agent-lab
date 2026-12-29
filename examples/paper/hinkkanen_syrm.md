# Hinkkanen et al. — synchronous reluctance current loop

Independent engineering transcription for the numerical experiments in section VI-B,
Figures 4 and 5, of DOI 10.1109/TIA.2015.2495288. Reviewed against the peer-reviewed
manuscript in Aalto's repository, including Eqs. 18–24, 29–33, Table I and Appendix B.
This file contains our formulation and assumptions. It is not the published paper.

## Physical and timing contract

The fixed-speed 6.7 kW four-pole SyRM has zero magnet flux, 0.55 ohm phase resistance,
45.6 mH nominal d inductance and 6.84 mH nominal q inductance. The q inductance alone
is multiplied by 0.5 or 2 for the mismatch cases. The peak current base is sqrt(2)
times 15.5 A and the peak voltage base is sqrt(2/3) times 370 V.
Electrical rotation is positive at 200 Hz. The clock is 0.5 ms, and the design
pole is exp(-2*pi*100*0.0005). Use zero current, sum and voltage at tick zero.
Step r_d to 0.15 pu at tick 40. Step r_q to 0.30, -0.30 and 0 pu at ticks
80, 160 and 240. Observe through tick 320. Values are sampled in the rotor frame.

## Sample update

In Eq. 24, x accumulates current error in A per update. The time factor is already
included in Ki. The aligned voltage held_d,q in V is the previous command.
An inverse Park transformation at angle theta[k+1] maps each new command to a
stationary vector for the next physical interval. The next sum must not be used
for this tick's output. All four states commit together. The unsaturated experiment
has no duty-cycle model, current limiter, load dynamics or PWM ripple.

next_d = x_d + r_d - i_d
next_q = x_q + r_q - i_q
cmd_d = kt_dd*r_d + kt_dq*r_q + ki_dd*x_d + ki_dq*x_q - k1_dd*i_d - k1_dq*i_q - k2_dd*held_d - k2_dq*held_q
cmd_q = kt_qd*r_d + kt_qq*r_q + ki_qd*x_d + ki_qq*x_q - k1_qd*i_d - k1_qq*i_q - k2_qd*held_d - k2_qq*held_q

Kt, Ki and K1 are in V/A, K2 is dimensionless. Design 4 uses the exact stationary
hold and Design 2 uses the literal first-order model of Eqs. 19–21 with Psi = I.
For the complex vector choice in Eq. 33, use A0 = 0, A1 = beta^2 F,
A2 = -beta (I + F) and B1 = (1 - beta) I in Eq. 30. The estimates are nominal for
all three q-inductance cases. Report discrepancies against the printed gains separately.

## Independent table check

Rounded comparison data from Appendix B, listed in row-major order. Convert Kt, Ki
and K1 to SI by multiplying by the ratio of the two peak bases. Keep K2 unchanged.
These four blocks form a separate controller for each nominal case. Do not replace
the equation-derived designs with these gains or use the diagnostic as a pass.

| Design | Kt (pu) | Ki (pu) | K1 (pu) | K2 (pu) |
|---|---|---|---|---|
| 2 | 1.444 -0.157 1.049 0.217 | -0.086 -0.146 0.950 -0.007 | 4.152 0.021 -0.064 0.606 | 0.534 0.174 -0.165 0.532 |
| 4 | 1.446 -0.160 1.058 0.221 | 0.148 -0.160 1.053 0.029 | 3.355 -0.006 0.059 0.496 | 0.486 0.157 -0.153 0.480 |
