# Gu et al. (2026) adaptive gain identification

DOI 10.3390/wevj17030145, World Electr. Veh. J. 17(3), 145, CC BY 4.0,
exact publisher PDF 20 pages, 6,282,855 bytes,
SHA-256 37628f691b3573ad58e48a4de3340b75bacc5ad7fb9cf6592867d7771203358c.
https://www.mdpi.com/2032-6653/17/3/145. No source/data is distributed.

```sh
pdftoppm -f 13 -l 13 -r 150 -png /local/source.pdf /local/page
python -m benchmarks.gu_adaptive_gain /local/source.pdf /local/page-13.png /local/result.json
```

Local reviewed 150dpi rendering SHA
495b7d4c906ea0ae15e262916a09789b56942ee8cf4a51ded6a79752109dd1e6.
Different renderer output does not silently pass; the exact fixture is
operator-local. Raw source extraction with Poppler 25.03.0,
pdftotext -enc UTF-8 - -, is 50,686 bytes,
SHA 9a66932696c69d4b8df0fdfa7d9aac8a233fdf9b33738963b6b8c70f5edbb23d;
10 control glyphs on pages 9/18/19, zero-based codepoint locations
retained in result. Original strict source importer rejects; independent
visually reviewed Eq18/21/24 typed source anchor is distinct, no source
cleaning or reconstructed equations.

Source Eq11 alpha=1/L (H^-1). Eq18 prints current increment x(k)-x(k-1)
equal to alpha*u+F without Ts; compiler rejects literal Eq21 mixed
dimensions. Independent candidate normalizes difference of increments by
Ts, compiles, applies explicit Eq24 hold when du=0. Eq21/23 literal
sign(0)=0 yields 0/0, not numeric gamma=1 without the branch. Source Eq24
uses ambiguous estimate naming, retain double-weighting reading separately.
Eq16 prints beta1 twice although Eq15 defines beta2=omega0²; no LESO
simulation, no author typo correction claim.

Fig10 source 600rpm/12Nm last 0.6–1s visible rendered red median231.469,
blue228.671 H^-1, conservative color envelope221.678–236.364/235.664,
±2 pixel gain guard1.399. Theory1/.00435=229.885 inside both. Fig11
displayed startup from0→600rpm with initial10/100/1000, terminal red
med226.300 with ±12.232 H^-1 two-pixel guard; envelopes207.951–238.532
or244.648. Blue heavily overlaid, only4–9 columns, not independently
identified. Color aperture is a terminal crop, not full original
acquisition or timing/settling claim. No source images embedded.

Native source Table3 25kHz, 300V, 4 poles pairs, R=.559ohm,
Ld=Lq=.00435H, flux=.2748Wb, fixed600rpm, iq equilibrium12Nm/(1.5pflux).
Independent engineering ±1/20V balanced midpoint command in stationary
hold; unexcited q axis is additional negative. No author virtual-vector
pattern, MPC, speed startup or controller gain k1 inferred. Test k1
1/10/100V, three source initial gains, three estimator interpretations
and midpoint command vs start-frame voltage representations.
6,000 native held intervals, 162 estimator branches, 323,838
estimator epochs (two axis updates each). Existing fixed-speed
native derivative and RK4 compared to independent augmented exact
matrix exponential, max2.52e-11A. Normalized estimator compiler parity 0.

Representative initial100/k1=10V, large excitation midpoint terminal
229.708/229.838 H^-1, literal raw-increment numerical result
.009188/.009194 (A/V rather than H^-1). Small excitation normalized
229.324/228.857. Unexcited q midpoint holds exactly100 (no identification),
but voltage start-frame rotation creates tiny/current-correlated apparent
q excitation: normalized terminal −3.555 with 1479 negative updates.
This is an explicit aperture/degenerate-excitation diagnostic, no
hidden nonnegative clamp or assertion of source failure. Both current
sample and voltage epoch are conditional, not claims about author DSP.

Source hardware waveform/control gain/actual k1/PE conditions unavailable.
No source numerical full-paper or independent hardware acceptance. No
MATLAB/Simulink execution.
