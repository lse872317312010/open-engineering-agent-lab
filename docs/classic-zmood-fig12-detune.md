# Zmood/Holmes original Fig. 12 resonant detuning (classic 4.2)

[DOI 10.1109/TPEL.2003.810852](https://doi.org/10.1109/TPEL.2003.810852),
IEEE TPEL 18(3), 814–822. Exact authorized nine-page PDF SHA-256
`b3bd83b4040d0365fec30c6e0639ee3ff6f18f476f517ad80fe70dc6a874221d`,
printed p. 819 (PDF page 6), Eq. (12) and Fig. 12.
This complements the existing Fig.9/11 and three-phase switched R-L
audits; it tests the resonant term's damping normalization, not the
total closed-loop current regulator or the original switched hardware.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_zmood_fig12_detune \
  --source-pdf /authorized/source.pdf --out /local/fresh-result.json
OEAL_ZMOOD_PDF=/authorized/source.pdf PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_classic_zmood_fig12_detune.py
```

Optional PyMuPDF for source crop, NumPy for analytic/independent oscillator
state response. No original PDF, raster or digitized trace points exported.
Source figure is the resonant term alone, with normalized K=1 and
omega0=2*pi*50 rad/s; omega_c in {0, pi/8, pi/2, 2*pi, 8*pi} rad/s.
The printed Eq.12 has resonant term transfer
2*K*s/(s²+2*omega_c*s+omega0²). Substituting exactly gives:
- finite peak magnitude K/omega_c for omega_c>0 (absolute peak falls
  as damping increases);
- relative half-power roots sqrt(omega0²+omega_c²) ± omega_c
  and exact relative -3.0103 dB bandwidth 2*omega_c rad/s, or
  omega_c/pi Hz; the four positive damping values give .125, .5, 2, 8 Hz.
  Relative bandwidth increases even as absolute gain falls;
- lossless case is singular at resonance, with no finite peak or
  relative half-power bandwidth. Detuning to 48 Hz gives -22.1633 dB
  at K=1 relative to unit gain; this supports the source's stated
  attenuation beyond 20 dB without treating a plot as absolute current
  transfer. At largest damping 8*pi, the 48 Hz magnitude is -29.0103 dB.

A separate non-source fixed Ki=1 experiment scales K=Ki*omega_c,
preserving unit peak; 48 Hz gains for increasing positive damping
are -30.286, -18.306, -7.134, -1.006 dB. Thus broader relative bandwidth
can improve detuned absolute gain when the peak/normalization differs.
This is a gain-scheduling tradeoff, not contradictory evidence to the
paper's fixed-K demonstration. No conclusion about actual loop margins,
PWM limits or sensor dynamics follows.

## Actual numeric source display
Use the exact source Fig12 crop (4× PDF points). Calibrate the labelled
100/1000 rad/s log axis and magnitude/phase axes. Four magnitude and eight
phase locations on the broadly damped omega_c=8*pi trace, away from plot
labels and annotated 48/50 Hz vertical lines, were manually localized by
its continuous widest phase transition/lowest near-resonant magnitude.
Extract dark visible line ink in each isolated strip with conservative
±4 pixel x/y display bounds. In addition, four magnitude shoulder regions
on the overlapping low-damping curves were read as a SET, not uniquely
the lossless curve. Independent oscillator state-space response is
verified over 201 frequencies per feature. No fitted parameters.

The 12 broadly damped source features overlap the printed Eq12 transfer
12/12, doubled-numerator branch 8/12 (all phase, zero magnitude), and
half-denominator-damping branch 1/12. All four overlapping low-damping
shoulder magnitude features are compatible with both literal and half
damping, not doubled numerator. The previously independent Fig9 audit
found 1/14 overlap with its printed Eq10 and 14/14 with doubled numerator.
The Fig12 result does not authorize carrying that doubling into all
gain-normalizations: source Fig9/12 and printed formula discrepancies
remain explicitly separate. No source error or author coefficient
correction is claimed without the actual implementation.

All results are source-scoped graphical/analytic comparison, not physical
frequency-response samples, a new closed-loop solver, hardware admission,
or original scientific acceptance.
