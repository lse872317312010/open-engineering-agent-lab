He et al., Sensors 26(3), 1072, DOI 10.3390/s26031072.
https://www.mdpi.com/1424-8220/26/3/1072
Agent transcription and independent derivation, NOT a publisher paper or verbatim quotation.
Scope: Table 1 SPMSM R=0.64 ohm, L=0.0055 H, flux=0.142 Wb, p=4, T=250 us. Frozen prescribed electrical speed, stationary alpha-beta voltage held throughout each interval; no mechanics, no switching or observer feedback.
Source (journal HTML, Sect. 2.1–2.2, pp. 4–6): i=id+j*iq, sigma=-R/L, w=p*mechanical_rad_s. Eq. 3 rotates a command applied at k*T by -w*t in the local frame. Compare Eq. 4 with Eq. 5 coefficients M=integral(exp((sigma-2j*w)*t),0,h)/L, C=-F*e. Eq. 6 plus Eq. 7, using the same parameter values in Delta and X, reconstructs (1+sigma*h)*exp(-j*w*h)*i+M*u-C. Isolate the EMF sign at matching state coefficient. No publisher correction or firmware behavior is inferred.
Independent corrected physical derivation: di/dt=(-R/L-j*w)*i+exp(-j*w*t)*u/L-j*w*psi/L; u is dq at START of local interval, representing a held stationary voltage. Let A=exp((-R/L-j*w)*h), B=exp(-j*w*h)*(1-exp(-R*h/L))/R, C=-j*w*psi/L*integral(exp((-R/L-j*w)*t),0,h). i_next=A*i+B*u+C.
Real-axis expansion: i_d_next=Ar*i_d-Ai*i_q+Br*u_d-Bi*u_q+Cr.
Imaginary-axis expansion: i_q_next=Ar*i_q+Ai*i_d+Br*u_q+Bi*u_d+Ci.
Second subinterval uses u_half=exp(-j*w*T/2)*u per the rotating projection at the midpoint. Composition checks an exact propagator under this hold. Eq. 8 supplies midpoint data and does not itself claim a semigroup identity. The timing offsets in Sect. 2.2 are assumed compensated.
Eq. 13 diagnostic only: set i_max=abs(i_initial), T_s=T and extend w to signed speed. This is neither a gating policy nor evidence of reverse-speed operation in the experiments.
