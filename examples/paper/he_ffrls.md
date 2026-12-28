# He et al. — scoped FFRLS transcription

Sensors 26(3), 1072 (published 6 Feb 2026), DOI 10.3390/s26031072
https://www.mdpi.com/1424-8220/26/3/1072
Self-authored mathematical transcription of the journal HTML and explicit test choices.
No identification accuracy, real-time or closed-loop admission is inferred.

§2.1 Eqs. (1)–(5). i=id+j iq, e=jωe, σ=-R/L, E=exp(-jωe h).
Stationary voltage held over a control period, projected into dq at each interval start.
Printed Eq. (5) M=int exp((σ-2jωe)t)dt/L, F=ψ int exp((σ-jωe)t)dt/L over [0,h].
Eq. (4) uses -F e. Eqs. (6)–(7) instead give y=i_next-E i-Δ, rows from
a=h[E i,u,e], X=[σ,1/L,ψ/L], Δ=(M-h/L)u+(F-hψ/L)e. Preserve both signs.
Evaluating Δ at an external fixed prior is a fixture. The paper does not close that dependency.

§2.2 Eq. (8), Fig. 2. Start and midpoint samples use θ and θ+ωe T/2.
Test interpretation uses consecutive [k,k+1/2] and [k+1/2,k+1] with h=T/2.
The full-period endpoint is available only at (k+1)T. Delay offsets approximately 1.5T
and 0.75T are assumed compensated. Neither the row timing nor the scheduling is firmware.
The alternative full-length midpoint row crosses the next hold. Eq. (8) alone cannot set it.

Inflate (9) — for a scalar row, first replace P_old by D=P_old/λ.
Project (9) — q=D a^T and den=1+a q for symmetric covariance.
Covariance (9) — P_new=D-q q^T/den. Store the six independent entries.
Innovation (9) — r=y-a w_old, using the same row as the covariance update.
Estimate (9) — w_new=w_old+P_new a^T r. This uses posterior covariance.
Serialize four rows per T. Skips use λ=1 and a=y=0. The row order, prior, noise
normalization (1 A), forgetting schedule and λ values are experiment choices.

§3 Eqs. (10)–(12). Γ positive current before/after midpoint is -(td+ton), toff.
For negative current it is -toff, td+ton. Add actual-minus-command error to the
command, using cyclic phases: Vdc(2Γa-Γb-Γc)/(3T)-(Vce+Vd)(2sa-sb-sc)/6.
The compensation test imposes synthetic half-period mean errors, without switching.
§3.2 Eq. (13) i_lim=|i|sin(ωe Ts). Text uses ≥, Fig. 10 uses > on all phases.
Test uses strict > at both starts, Ts=T, positive speed, and freezes skipped periods.
§4 Table 1. R=0.64 Ω, L=5.5 mH, ψ=0.142 Wb, p=4, T=250 µs.
§4.1 uses 500 and 2000 rpm, 4 N m, d-axis 0.5 A at 10 Hz.

Independent derivation from (1)–(3), deliberately separate from (6)–(7).
With ρ=exp(σh), B=(1-ρ)/R and H=int exp((σ-jωe)t)dt, define
z=i_next-E i=(ρ-1)E i+B E u-jωe ψ H/L.
Subtract the two real equations to remove the constant real EMF, keep both imaginary
equations. The exact parameters are [(ρ-1)/h,B/h,ψ Re(H)/(L h)], recovered through
R=-w0/w1, L=-R h/log(1+h w0), ψ=w2 L h/Re(H). This is a new constant-speed
regression, not an erratum. Only the scalar-row update (9) is shared.

Additional independent timing check. Instead of differencing only adjacent real
rows, subtract the real part of the first accepted start row from both real rows.
This fixed reference also eliminates constant EMF. Its noise would be shared by all
differences. No stochastic optimality or experimental performance is asserted.

Fig. 8 also motivates a separate current-regulated test with prescribed speed.
It uses the existing OEAL dq PI, synthetic prior-based gains, ideal measurements
and zero additional delay. No author PI gains, speed loop or feedback from the
estimated parameters to the control law are assumed.
