# Yuan, saturation identification probe for the preceding rotating benchmark

Yuan, Wen, Niu and Hu, DOI 10.1109/TIE.2025.3567673, IEEE TIE 72(12), 12253–12263.
The PolyU version is a pre-published, final accepted manuscript, pp. 3,5–8.
https://ira.lib.polyu.edu.hk/handle/10397/118336?mode=full
https://ira.lib.polyu.edu.hk/bitstream/10397/118336/1/Yuan_High_Damped_Digital.pdf
§III.E does not give a numerical back-calculation rule. The hardware results in
§IV.A and Fig. 9(d) use an iq step from 1 to 3 A at constant speed, with β=0.64
and σ=0.95. No test below identifies the author's actual speed, bus or limiter.
The model is the prior candidate, with an additional offline diagnostic.

Let K=βL/T, F=K, Γ=1−RT/L−jωT, Ξ=FT/L and Q=exp(2jωT).
Error (19). δ=i_ref−i, complex d+jq.
Proportional (19). P=Kδ.
Integral residue of (16). KI=K[(1+σ)(1−Γ)+Ξ]/(1+β), I1=KI δ.
Inertia residue of (16). KN=K[(σ−β)(β+Γ)−Ξ]/(1+β), N1=KN δ.
Accumulate (19). I[k]=I[k−1]+I1[k−1], N[k]=N1[k−1]−βN[k−1].
Storage (19), Fig. 7. The z^−1 branch taps U1 before EMF, rotation and limiter.
Compensated (19). U1=P+I+N−F i−σ U1_prev, before any independent extra path.
Voltage (19). U=Q(U1+jωψ). The limiter acts on U. Eq. (19) mixes A,B,L,R and
(18) contains σ(β+1)/T alongside resistances. Use independently derived (16)
residues and record the unit ambiguity. No implicit repair of (18) or (19).

Junction Fig. 3 (p. 6). A negative branch joins the output of 1/(z−1)
upstream of the P,N sum. A comparison takes pre-limit (+) and limited (−) voltage.
An unscaled return directly into an I input or N state cannot be read from the figure.
The contents and timing of that block are not specified. Fig. 7 (p. 7) puts a final
Anti-Windup block after rotation without an explicit path to the PIN states.
[4] Harnefors and Nee, DOI 10.1109/28.658735 (1998) p. 138, (42)–(45),
suggests equivalent-error inversion in a different DIMC structure. Its gain and state
order do not specify this PIN implementation.

Residual independent hypothesis. r=Q^−1(U_limited−U). With I,N,i and memory fixed
the instantaneous error correction is r/K. Clip at issue time in a stationary circular
SVPWM model. The limiter result is known before the single state commit. It does not
feed the raw voltage computation algebraically. The next period applies that command.
Feedback independent hypotheses. Store I1+gI r and N1+gN r, optional gI=KI/K
and gN=KN/K. No gain is inferred from the figures. An accumulated external branch
at the integral output produces the same effective I as the gI increment.
Memory independent hypotheses. Store U1+m r, m=0 before limiting and m=1 after
back-projection. A separate Fig. 3 inspired path can subtract d r[k−1] directly
before the compensation block. The two locations have identical external outputs
whenever σm+d agrees. The implemented pair (m,d)=(1,0) and (0,σ) is a witness.
Their internal memories differ. Samples of the stored state are required to resolve it
without additional structural assumptions.

Identification on complete, aligned command traces, independent of controller gains g.
First propagate uncorrected I0,N0 using observed errors and the known initial state.
Let C[k+1]=C[k]+r[k], D[k+1]=r[k]−βD[k], both initially zero.
Subtract Kδ+I0+N0−F i−σ U1_prev(raw) from the reconstructed raw U1.
The result is gI C+gN D−(σm+d) r_prev. Fit only this three-column family, with
no estimate on rank deficiency. The four columns for gI,gN,m,d are dependent.
This checks identifiability under these assumptions only. The actual limiter and
PIN anti-windup remain unconfirmed. No production use or hardware claim.
