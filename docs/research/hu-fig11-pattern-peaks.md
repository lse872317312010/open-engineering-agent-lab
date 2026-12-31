# Hu fixed24 Fig.11: source vector peaks versus conditional three-pattern replay

DOI 10.1109/TTE.2025.3619989. Institutional accepted manuscript, exact 12-page
PDF (4,287,763 bytes; SHA-256
`785cbaadc2ccc0520bf99ac14cf90da2f4a531fa864be0dd7e69eea1be5c02f6`).
Personal-use source, no redistribution of PDF, figure, or reconstructed samples.

Fig.11 p8 has three original vector plot panels, checked against its legend
glyphs, independently reviewed text labels (K=.2, .3, .4 and dual-only .5),
current-axis ticks 1–7 A, time ticks 0/.5/1/1.5 ms, and a black dashed step
around .100 ms. The displayed high reference is compatible with 6.6 A; the
initial level is compatible with 1.6 A. The q-axis interpretation is conditional
on the adjacent Fig.12 description, not a separately labeled D/Q measurement.
No original ADC samples, d-axis waveform or unseen peaks recovered.

The vector stroke center and source axis calibrations provide only aggregate
peak bounds. Independent 1pt/2pt perturbations include half stroke width
(.5pt), half grid line width and axis localization; deterministic display
bands, not confidence intervals. Peak centers (A):

| Pattern | K=.2 | K=.3 | K=.4 | K=.5 |
|---|---:|---:|---:|---:|
| dual dq | 6.460 | 6.593 | 6.628 | 6.940 |
| constant dq | 6.459 | 6.668 | 7.183 | not displayed |
| constant alpha-beta | 6.475 | 6.692 | 7.292 | not displayed |

The source reports larger overshoots for the two constant patterns when K≥.3.
The center differences agree at .3 and .4, but each .3 comparison overlaps
both display bands. At .4 both orderings survive the broad bands. No .5
between-pattern comparison is possible. The source's .2 case is not claimed.

Reuse existing OEAL native fixed-speed electrical RK4, exact stationary
voltage hold and Eq7 coefficients, separate independent complex coefficient
calculation and Eq18 position-form controller/analytic SPMSM plant. No source
fit. Table I R=.57 Ω, Ld=Lq=3.75mH, Vdc=300V, 5 pole pairs, 1500rpm
(125Hz electrical); source n=2,m=1, Th=50us, Ts=100us. The prior Fig12a
effective flux proxy .08853484Wb is frozen (not source PM flux). Fig11 alpha_A
not stated; .1/Ts is the conditional Fig12 convention, zero is a sensitivity
counterexample. At ideal nominal tracking both produce almost identical q
peaks; actual alpha_A cannot be inferred. No anti-windup equivalence claimed:
reject voltage headroom breach, no switching/carrier ripple, actual ADC and
PWM clock and inverter nonidealities unknown. Initial equilibrium and
0.1ms reference change; 18 samples at 100us and 17 physical intervals with
34 half-holds, last sample only. Actual conditional first current response at
k=2; first new word at half-slot 3. Two independently generated controllers
and currents, not merely comparing native and analytic given same issued word.
The controller uses the historical conditional DC-identity convention
`beta=|p+q|^2`, rather than the literal printed Eq.14 trace, physical elapsed
angle per `Th` rather than a literal alternate `i/n` reading, and feedback
scaling `R_A/L`. These are the explicit prior `ab3_hu` interpretations,
not adjudications of the author’s printed expression or actual firmware.
No source fit or author control implementation is inferred.

20 conditional cases ×34 half-holds=680, plus 34 wrong-angle negative.
Normal native/analytic current parity within 2.2e-13 A and independently
generated command difference within 4e-12 V. No voltage clipping. For each
alpha branch, seven of ten peak centers inside 1pt display band; all ten
inside 2pt band; retain three narrow misses (constant alpha-beta .4,
constant dq .2, dual .5). Model peak K=.4 dual 6.620 A versus both constant
7.154 A. The wrong-angle negative creates a deviation before the first new
word and 0.258A max d current while q peak drops to 6.598A; smaller apparent
overshoot alone does not validate the port epoch. No original hardware,
whole controller or publication scientific acceptance.

Run offline against the exact private source:

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.hu_fig11_pattern_peaks --pdf /authorized/source.pdf --out /local/new.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.hu_fig11_pattern_peaks --pdf /authorized/source.pdf --verify-only /local/new.json
```

Tests use `OEAL_HU_FIG11_PDF` for source-present cases; the source-free
native and uncertainty guards still execute with NumPy only. No source row,
raw vectors, private path, or paper graphic emitted in the aggregate.
