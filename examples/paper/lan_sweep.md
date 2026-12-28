# Lan et al. — conditional open-loop correction

Energies 18(16), 4306 (13 Aug 2025), DOI 10.3390/en18164306
https://www.mdpi.com/1996-1073/18/16/4306
Self-authored transcription, not measured data.
§2.2 Eq. (3), Figs. 3, 6. Three pulse pairs per level, simultaneously with d DC.
The inset shows +U for h, zero for h, -U for h. Test both h=100 µs in text and
h=200 µs in §2.3. Inter-pair spacing near 50 ms is read approximately from Fig. 6.
The averaging, ADC phase and filter windows are not specified sufficiently to replay.
Eq. (3) also uses R=ΔUd/ΔId and Ld=R sqrt((I2²-I1²)/(I1²ω1²-I2²ω2²)).
§3 Eqs. (5)–(12). Ts=100 µs. Delay is minus the high-frequency unwrapped open-loop
phase slope vs ω above 1 kHz. Eq. (9) uses feedback/reference. The Fig. 11 signal
processing inset shows its reciprocal. Both orientations must be distinguished.
§4.1 Eqs. (13)–(15) approximate a complex ratio by its real part. Test the residual.
Phase (16) — τ=L/R=tan(atan(ω Ls/Rs)-arg(G)-π/2-ω TΣs)/ω. Host computes tangent.
Magnitude (16) — R=(ω²Ls²+Rs²)/(ω TΣs |G| (ω²Ls τ+Rs)), γ=1 during probing.
Inductance (16) — L=R τ. Use the 1–500 Hz sweep band.
Mean (19) — arithmetic means of accepted per-frequency L and R on a fixed full grid.
Gains (20) — Kp=γ Lfinal/TΣs and series Ki=Rfinal/Lfinal. The OEAL parallel
integrator coefficient is Kp times this series Ki, per §3.2 GPI=Kp(1+Ki/s).
§4.2 Motor 1 uses KL,KR=(0.94,1.08) or (1.04,0.98), default γ=0.5.
Fig. 19 specifies a chirp. Use a synthetic periodic, mean-removed 1–3200 Hz linear
chirp and retain a coherent multisine control. Half-tick command delay, OEAL SVPWM.
Windows of the authors' sweep filters, actual implementation and raw ADC data are unknown.
