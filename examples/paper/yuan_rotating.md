# Yuan et al. — fixed-speed unsaturated transcription and independent residues

DOI 10.1109/TIE.2025.3567673, TIE 72(12), 12253–12263, Dec 2025.
Reviewed PolyU pre-published manuscript pp. 3, 5–8, not the IEEE version of record.
https://ira.lib.polyu.edu.hk/bitstream/10397/118336/1/Yuan_High_Damped_Digital.pdf
Self-authored notes. §II.B SPWMS, one computation period. §III.A Eqs. (3)–(6).
For Ld=Lq=L, J ↔ j. Γ=1-RT/L-jωeT, Δ=(T/L)exp(-2jωeT), Ξ=FT/L.
§III.C Eqs. (15)–(16). In the frame before the common rotation, with K=βL/T,
C=K[(z+σ)(z-Γ)+Ξ]/[(z-1)(z+β)]. This definition defers rotation to the output.
§III.D, §IV.A and Fig. 9(d). β=0.64, σ=0.95, choose F=K. §IV has
R=0.6 Ω, L=1.8 mH, p=4, ψ=0.15 Wb and T=100 µs. The reported 2.5 µs deadtime
and inverter compensation are outside this ideal average-inverter witness.

Error (19) — δ[k]=i_ref[k]-i[k] in dq, positive q is imaginary.
Proportional (19) — P[k]=K δ[k].
Integral residue — from (16), KI=K[(1+σ)(1-Γ)+Ξ]/(1+β), I1[k]=KI δ[k].
Inertia residue — from (16), KN=K[(σ-β)(β+Γ)-Ξ]/(1+β), N1[k]=KN δ[k].
Accumulate (19) — I[k]=I1[k-1]+I[k-1], N[k]=N1[k-1]-β N[k-1].
Compensated (19) — U1[k]=P[k]+I[k]+N[k]-F i[k]-σ U1[k-1].
Voltage (19) — U[k]=exp(2jωeT)(U1[k]+jωe ψ). Column-vector complex convention.
Storage experiment — prior U1 plus a diagnostic correction dU. Zero for unsaturated
and pre-limit storage. The post-limit hypothesis sets dU to the previous limiter residual
rotated back by -2ωeT. Neither storage hypothesis implements integral anti-windup.

Printed Eq. (18) includes σ(β+1)/T in the inertia coefficient where other addends
are resistances. Eq. (19) also mixes A,B with L,R. In the independently decomposed
Eq. (16) the corresponding term is σ(β+1)L/T. Do not silently replace the manuscript.
Fig. 3 shows a back-calculation path and Fig. 7 shows a final Anti-Windup block.
No gain, exact limiter geometry, complete update or implementation source is assumed.

Yuan [4] is Harnefors & Nee, IEEE Trans. Industry Applications 34(1), 1998, p. 138,
DOI 10.1109/28.658735. Its Eqs. (42)–(45) invert a saturated DIMC command using
the direct gain Dc+T Bc and update integrator states with an equivalent error.
A diagnostic unique to our fixed PIN port follows by holding I, N, F i, memory and
EMF fixed: the error change that reconstructs the saturated command is
exp(-2jωeT)(U_after-U_before)/K. This is an instantaneous inverse identity.
It is never sent to an integrator or inertia state, and [4] does not select how
the additional PIN lag or ARTF memory should be updated.
