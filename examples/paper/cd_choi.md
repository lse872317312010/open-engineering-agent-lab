# Choi et al., Scientific Reports 14, 28985 (2024)

https://doi.org/10.1038/s41598-024-77701-2
https://pmc.ncbi.nlm.nih.gov/articles/PMC11584787/
Source reviewed against PMC article HTML equations (published 2024 version).
The structured math in (13)–(14) resolves the derivative ambiguity of PDF
text extraction. It uses current, dz/dt and an algebraic disturbance estimate.
Target Eq6,20. di*/dt=W(reference−i*). Integrate a held reference and
W independently as a monitor of the desired response.
Error before Eq11. e=reference−measured dq current.
Coupling Eqs8–10. Use c=ω[Lq0 iq,−Ld0 id−ψ]. Eq9 writes ud for the q
input and ψ0, while Eq10 uses the vector [ud,uq] and its q0 definition
has unindexed ψ. Preserve both flux readings with the two-axis input.
Estimate Eq14. d_hat=z+l L0 i. Together with Eq13 this gives Eq16
under the matched input port and continuous-time hypotheses.
Command Eq11. u=s L0 W e+R0 i−c−d_hat, s=−1 as printed and +1 in a
separate branch motivated by Eqs20 and 22. The plant receives a constrained
voltage and may incur a one-tick delay. The DOB voltage port is explicit.
Bandwidth Eq12. Forward Euler W1=W+T γ (||e||²+ρ(W0−W)). Either use W
in the request or update first and use W1. The latter is a sensitivity test.
Observer Eq13. z1=z+T l (R0 i−c−u_port−d_hat). Hold measured current over
the controller update. The positive sign is a distinct hypothesis indicated by Eqs15,20,22.
Comparator Eqs30–31. u=L0 W0 e + J−c(ψ0), dJ/dt=R0 W0 e. Use the
old integrator then advance once. No integral correction added on clipping.
Experimental sinusoidal references. 15+10 sin(2π f t) A for f=20,40,60 Hz
and 20 A for regulation. Speed 1200+70 sin(2π 10t) rpm. Fixed 15 V DC
with 100 μs ticks. Use finite RMS and square root of finite error energy
separately. The paper shows an integral to infinity without specifying a
finite recording normalization. The stress pulse, delay, bus sag, initial
conditions and held-speed approximation here are synthetic.
