# He, dynamic correction and timing experiment

Journal version J. He et al., Sensors 26(3) 1072, published 6 February 2026,
DOI 10.3390/s26031072, https://www.mdpi.com/1424-8220/26/3/1072
Related disclosure P. CN120377745A, Chongqing University, 25 July 2025,
https://patents.google.com/patent/CN120377745A/zh
https://patentimages.storage.googleapis.com/17/71/6a/5572a78fca46f5/CN120377745A.pdf
This is an original, partial transcription. The two publications are separate records.
Shared names are He Sidong, Xiang Xuewei, Li Hui and Li Shuai. No firmware is implied.

Use d+jq, e=jω, σ=−R/L, b=1/L, c=ψ/L. J (1)–(4) use −Fe.
Rotation J (3),(6),(8). x=exp(−jω t_rot)i, each starting dq current is local.
Response J (5). H_f=∫[0,τ] exp((σ−jf)t)dt, M=b H_2ω, F=c H_ω.
Exponential numerical implementation. Put z=στ/4, |z|≤0.5. Evaluate
φ(z)=∑[n=0..15] z^n/(n+1)!, r=1+zφ(z). H_0/τ≈φ(z)(1+r)(1+r²)/4,
ρ−1=σ H_0. Positive ω and real sin,cos values from the fixture avoid a singular H_f.
Correction J (7). Δ=(M−τb)u+(F−τc)e. g, m are optional independent
corrections. g restores (ρ−1−στ)x. m substitutes M=b exp(−jωτ)H_0
from integrating the stationary hold in (1)–(3). Neither is J (5)–(7).
Regressor J (6). y=i_end−x−Δ, A=t_A[x,u,e], X=[σ,b,c].
The two e signs in A and Δ are positive in J. Each sign can be toggled individually
as a test. A new physical variant uses both negative signs plus g and m.
Inflate J (9), P (15). For each real scalar row divide prior covariance P by λ.
Project J (9), P (15). q=P aᵀ, d=1+a q, using inflated P.
Covariance J (9), P (15). P⁺=P−q qᵀ/d.
Innovation J (9), P (15). r=y−a w for prior w.
Estimate J (9), P (15). w⁺=w+P⁺ aᵀ r. Serialize d then q as in the earlier patch.
Refresh P [0073] pp.11–12. After recursion use current parameters to update Δ
for the next recursion. We distinguish fresh local data times cached parameters
from carrying an already evaluated Δ across updates. Granularity, initialization,
gate scheduling, row order and forgetting factor are experimental choices.
Mask J (13), Figs. 2,10. Zero both row vectors and responses on skip and set λ=1.
The command and sample at a half start k+h/T are transformed at θ+ωh, including
midpoint voltage projection. An update is possible only at the end of that half.

P [0024]–[0026], [0055]–[0058] Eq. (4) and Fig. 2 use successive endpoints
k → k+1/2 → k+1, Ts=T_pwm/2, with left-hand rotations T_pwm then Ts.
P [0058] substitutes T/2 into Δ at the midpoint. The meaning of T in A is unresolved.
P (6) labels the voltage coefficient H, (13) uses M. P (12) prints a current
column without T. Running it with σ=−R/L is dimensionally inconsistent.
P (11) has a positive lower-left sine, unlike J (3). In (16) the voltage timing
denominator uses Ts instead of J (12)'s T_pwm. No unique runnable P is asserted.
Mixed tests retain J's dimensional column, M and rotation convention. They change
one or more durations (t_rot, τ, t_A) of the first half to T_pwm explicitly.
The high-speed simplification P [0071] requires ω²≥10σ². Check it independently.
For all tests sample interval h=T_pwm/2=125 µs. With ideal alignment no delay is
added. J §2.2 only approximates the 1.5T and 0.75T delay offsets. Angle perturbations
are synthetic sensitivity tests. No sampled DSP schedule or calibration is claimed.

Version check. J was read against the updated version of record, PDF v2
(11 February 2026, pp. 4–6). The HTML revision is dated 2 September 2026.
https://www.mdpi.com/1424-8220/26/3/1072/notes
https://www.mdpi.com/1424-8220/26/3/1072/pdf
The original 6 February PDF was not compared. P was read on pp. 7, 9–12,14.

Independent sign witness. Take E=exp(−jωh), Ei=A real, Eu=U positive real,
0<ωh<π/2, σ<0, b>0 and c>0. In J (1)–(3), q_end=−cω Re(H_ω)<0.
With ONE common parameter vector in J (5)–(7), q_end=bU I+cω Re(H_ω)>0,
where I=∫[0,h/2](exp(σt)−exp(σ(h−t)))sin(ω(h−2t))dt>0 by pairing t,h−t.
This also holds for the sign comparison with distinct positive true and fitted vectors.
A transient, stale Δ need not satisfy the same-vector hypothesis. J (4) already has
the physical EMF sign. In J (4), the term bU I remains. With a stationary-hold input
and exact decay supplied independently, the q-only fixed-R,L, exact-data map is
s_A c_new=−(1−κ)c_true+s_F κ c_old, κ=1−Re(H_ω)/h in (0,1).
When s_A=s_F=+1 this scalar map has a negative fixed point. This is not a general
FFRLS convergence theorem. If both signs are reversed and the prior is reflected,
D=diag(1,1,−1), w'=Dw, P'=DPD and a'=aD yield the same y, innovation and denominator.
The two resulting signed trajectories cannot distinguish a different output convention.
A negative estimate is retained under J's printed X. No absolute value is applied.
