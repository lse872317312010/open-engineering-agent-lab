He et al., Sensors 26(3), 1072, DOI 10.3390/s26031072.
https://www.mdpi.com/1424-8220/26/3/1072
Agent transcription and independent derivation, NOT a publisher paper or verbatim quotation.
Scope: Table 1 SPMSM R=0.64 ohm, L=0.0055 H, flux=0.142 Wb, p=4, T=250 us. Frozen prescribed electrical speed, stationary alpha-beta voltage held throughout each interval; no mechanics, no switching or observer feedback.
Source Eq. 4–7: the printed input integral uses twice the electrical angular speed and Eq. 4 versus Eq. 6–7 changes EMF sign. The original printed alternatives must remain as negative witnesses.
Independent corrected physical derivation: di/dt=(-R/L-j*w)*i+exp(-j*w*t)*u/L-j*w*psi/L; u is dq at START of local interval, representing a held stationary voltage. Let A=exp((-R/L-j*w)*h), B=exp(-j*w*h)*(1-exp(-R*h/L))/R, C=-j*w*psi/L*integral(exp((-R/L-j*w)*t),0,h). i_next=A*i+B*u+C.
Real-axis expansion: i_d_next=Ar*i_d-Ai*i_q+Br*u_d-Bi*u_q+Cr.
Imaginary-axis expansion: i_q_next=Ar*i_q+Ai*i_d+Br*u_q+Bi*u_d+Ci.
Second subinterval uses u_half=exp(-j*w*T/2)*u; the independently derived recurrence must compose exactly for the same held stationary voltage.
