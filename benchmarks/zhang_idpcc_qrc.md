# Zhang et al. (2026) incremental deadbeat / quasi-resonant control

DOI 10.3390/electronics15173790, Electronics 15(17), 3790, CC BY 4.0.
Exact publisher PDF 26 pages, 3,418,225 bytes,
SHA-256 b5e17b7a0f74c56f5c73df767e6ed4c787c75ff1aae710dc05ee694d0764a52c.
https://www.mdpi.com/2079-9292/15/17/3790.
Supply authorized local PDF and reviewed 180dpi page20 render, not distributed.

```sh
pdftoppm -f 20 -l 20 -r 180 -png /local/source.pdf /local/page
python -m benchmarks.zhang_idpcc_qrc /local/source.pdf /local/page-20.png /local/result.json
```

Exact page render SHA
2b88e03bd5b97c182d33644e27780ba86364217e30733bd392101ac75c4460b8.
Poppler 25.03.0 standard raw extraction
78,353 bytes SHA f0f7b0bf8bc0bc055db170a55ef3deaa9e6e0580a236593854b57d1c84ca0bff,
34 control glyphs on pages5/7/8/9/11/12 with exact locations retained.
Strict importer rejects; independent typed Eq20 source compiled, no
silent cleaning. Eq5 p5 visual original mismatch decomposition is
consistent; Eq9 printed minus Delta C vs direct subtraction plus Delta C
only matters when speed changes, unlike source constant-speed Eq10.
Eq17 uses fal(Delta error) rather than difference of two fal(error)
terms; tuned example e=2 then1 gives .164733586 vs1.0, not equivalent.
Keep printed incremental observer as separately defined candidate.
QRC Eq18–20 independently checked bilinear transform at fixed speed:
zero-speed ideal numerator/denominator cancel pole1, but full recurrence
state is not strictly Schur; ±1 rpm radius ~.99993/.99996, ±50
~.99950/.99914. No global/time-varying stability claim.

Source Fig12 actual rendered phase-A FFT: 46 bin positions, 1.11Hz
nominal resolution, clipped fundamental bin3 excluded. Use visible
color-bar height and ±2/4-pixel guard, not reconstructed author
acquisition. All non-DC nonfundamental bin RSS PI7.408% and IESO4.268%
each includes reported7.43/4.26 inside guard. Proposed2.921%,
±4pixel upper3.025% excludes reported3.25% under that definition;
including DC changes3.149% with wide upper3.259%. Keep alternate
harmonic-only and DC-included results; no author-error claim because
original FFT window, exact bin inclusion and waveform unavailable.
5th/7th displayed bins separate. Fig11 and Fig13 colored speed envelopes
and ±3px uncertainty retained; finite visible trace only, not raw data.

Native source Table1/2 50rpm, 10kHz, R=.077Ω, L=.745mH,
4 pole pairs, flux=.1781Wb, inertia .01225kgm² (unused fixed speed),
1Nm current target, 1V orthogonal sixth harmonic at command port.
540V is Table3 hardware bus, used conditionally. No speed loop or
DDPG actor; initial and tuned Table2 eight scalar gains fixed. Eq10/13
one-step queue, Eq17 prior increment disturbance estimate, two plausible
compensation placements (prediction plus command, prediction only)
because source does not fully specify port timing. QRC additive voltage
command and physically clipped vector separate; command and applied
voltage saturation separately counted. Compare source text half-R,
2L mismatch common (SPMSM A/B) and only q-axis L (source prose q-axis)
as explicit engineering interpretations. Fixed-speed current-only
experiment 1.2s each; three electrical-cycle 0.9s window final, not
source 10s speed/startup/load transient. Source actor weights and exact
online parameter timing unavailable.

18 branches, 216,000 native stationary held intervals; independent
augmented analytic matrix exponential max3.36e-10A, QRC compiler
arithmetic parity zero. Nominal IDPCC phase harmonic THD .538869%,
initial IESO .351777%, initial IESO+QRC .024391%, tuned IESO .177875%,
tuned IESO+QRC .006023% (conditional fixed-speed, not source hardware).
However all mismatch branches are current tracking failures despite
bounded numerical completion: common RMSE20.89–20.95A, q-only32.16–35.75A,
4493–5988 approximately applied voltage clips per 12k samples; command
clipping even more. THD alone can be small while current amplitude
and tracking are severely wrong. Preserve failures without claiming
author complete controller failure. No source numeric full-paper or
independent hardware acceptance; no Simulink or DDPG execution.
