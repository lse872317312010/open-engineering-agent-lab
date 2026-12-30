# Z. Li, H. Yang, J. Wang, Y. Wang, L. Zhou. Energies 18(11), 2894 (2025)
https://doi.org/10.3390/en18112894
https://www.mdpi.com/1996-1073/18/11/2894
https://www.mdpi.com/1996-1073/18/11/2894/notes
Reviewed publisher HTML updated 31 August 2026 19:00 CEST and linked figures,
not the PDF. Original article 30 May 2025. Short equation transcription and
independent interpretation. No original traces or instrument files.

Filter Eq1 in d+jq. Lf di_i/dt = u_i - u_f - Rf i_i - j omega Lf i_i.
Capacitor Eq2. Cf du_f/dt = i_i - i_f - j omega Cf u_f.
Motor Eq3. Ls di_f/dt = u_f - Rs i_f - j omega (Ls i_f + psi_m).
Input u_i is average inverter voltage. In Fig2 feedback is i_f (motor current).
Polynomial Eq4. y=i_fq, u_p=u_iq, D=Cf Lf Ls, b0=1/D, a0=(Rs+Rf)/D, a1=(Lf+Ls)/D, a2=(Cf Lf Rs+Cf Ls Rf)/D. y''' + a2 y'' + a1 y' + a0 y = b0 u_p + f_l.
Physical alternative. Eliminating Eqs1-3 at rest adds Rf Rs/(Lf Ls) to a1. Keep Eq4 intact. The residual may enter f_l. No author correction is inferred.
Extended Eq5. x=[y,y',y'',x4] with x4=y'''-b0 u_p. The upper shift chain has ones above the diagonal. Bottom row [0,-a0,-a1,-a2]. Input [0,0,b0,-a2 b0]. h=f_l' enters only the last row. C=[1,0,0,0].
Scaled independent implementation. Multiply state j by T^(j-1). Every scaled state is in A. The matrices use the same similarity. Beta=b0 T^3 in A/V. Errors and feedback use the scaled coordinates below.
TD Eq7. Third order reference chain with final row [-wt^3,-3 wt^2,-3 wt] and last input wt^3. Reference constant on the interval.
Gains Eqs8-9. Kv=[wc^3,3 wc^2,3 wc]/b0 and Kx appends 1/b0 before scaling.
Current Eq10, Fig3. Correct the prior at k with Lbar*(y(k)-C prior(k)). Prior(k) uses u_p(k-1)=u_c(k-2). Store the next prior after the correction with u_p(k).
Current poles Eq12. Characteristic polynomial of (I-Lbar C) Phi equals (z-exp(-wo T))^4.
Current command Eqs13-14, Fig3. u_c(k)=Kv v(k)-Kx corrected(k). TD uses r(k-1) to reach v(k). Eq11 writes I+T A and T B even though the prose also mentions backward Euler.
ZOH Eqs15-20. Hold u_p and h over each sample. Phi=exp(A T). Gamma and Delta integrate exp(A t) times the input columns over [0,T]. ESO prediction sets unknown h=0.
Delay Eq21, Figs3,5,7. The z^-1 output u_p(k) feeds both plant and improved ESO. A software limit or delay perturbation is an independent experiment.
Predictive Eq22, Figs5,7. xhat(k+1)=Phi xhat(k)+Gamma u_p(k)+Ld (y(k)-C xhat(k)).
Lead Eq23, Fig5. u_c(k)=Kv v(k+1)-Kx xhat(k+1).
Predictive poles Eqs24-25. Choose det(zI-Phi+Ld C)=(z-exp(-wo T))^4. The autonomous error equation presupposes matched input and no new h.
Tracking Eqs13,31-33. Store v(k+1)=Phi_t v(k)+Gamma_t r(k). Eq13 uses forward Euler. Eq31 uses ZOH. wt=2 wc.
Margins Eqs26-30,34. Proposed return ratio Kx(G1+Gp G2), Gp=C(zI-Phi_p)^(-1)Gamma_p. Eq34 prints R/Y on the left. Track the right-hand expression as Y/R and retain this conflict.
Numbers Tables1-3. Bandwidth triplets (control, observer, TD) in Hz are ZOH/Pre (500,1500,1000), Euler/Pre (300,600,600), ZOH/Cur (300,600,600), Euler/Cur (150,600,300). Convert to rad/s for angular coefficients.
Table3 SI. Lf=.0022 H, Rf=.5 ohm, Cf=.000011 F, Ls=.0065 H, Rs=1 ohm, 4 pole pairs, psi_m=.086 Wb, In=3.5 A, Pn=750 W, nn=1500 rpm, J=.005 kg m^2, dc=311 V, fs=10000 Hz. Section 5 describes 1 us dead time. No switching or sensor model is inferred.
Branches. The physical calculation keeps Eqs1-3. The companion controller normally uses the printed Eq4. Use the alternative only in labeled comparisons. The fixed-speed d controller repeats the q law as an explicit assumption. The held voltage is in synchronous dq except for the separate stationary-word probe.
