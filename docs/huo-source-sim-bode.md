# Huo fixed24 exact Fig8 simulation Bode evidence and Eq3/5 scope

DOI [10.15938/j.emc.2024.09.014](https://doi.org/10.15938/j.emc.2024.09.014),
exact journal PDF 8 pages, 11,010,582 bytes, SHA256
840e691c5528b51bad8f3c7c7fba9cc621bf63cf60fad1a6a0a417584c0234a9.
Author source obtained via normal public journal download (no redistribution
license asserted). No source PDF or raster included. New gate distinct from
previous Fig11/12 experimental DAC diagnostics and native lifted model.

Fig8 source simulation Bode is an embedded CMYK raster, xref18 on exact
PDF page6, converted locally by PyMuPDF to RGB 1890x1167 (SHA256
cad59d96eb555333da04a636252958988b405ad019223deb5fd3f9e7a094e52b).
Log frequency axes visually anchored x297..1805 for 10..100000 Hz, phase
y550..920 for 0..−135°, amplitude y50..510 for 0..−40 dB. Three color
thresholds and three column offsets, three-column ink aperture; ±1.5°
or ±.35 dB aggregate display allowance. Visually selected broad phase
bands exclude off-curve color speckle; not a statistical confidence
interval or a reconstruction of original FRF. Require >=6/9 variants,
retain unresolved ASM gain where colors overlap. Read only selected points.

All three source labels653/821/1370 Hz are compatible with −45° displayed
phase, SSM/CRM absolute gain near 0 dB and not −3 dB; ASM gain unresolved.
No separate measured DC gain, magnitude crossing or raw switching waveform
recovered. Fig9 reports source simulation sine phase values at250/300 Hz.
All six lie outside the selected Fig8 phase display aperture (same mode and
frequency), indicating that a common exact frequency-response interpretation
is not established. Different operating/reference/sample alignment/plot data
may explain this; no inference of author mistake. At5→8kHz the SSM source
display shows definite phase recovery (ASM ambiguous; CRM no recovery).
This occurs below source 20kHz sample Nyquist; source plot extends to100kHz
but do not claim an actual discrete-frequency response beyond Nyquist.

Source Eq3/4 continuous second-order lag approximation, K=R/Ki, damping
1/sqrt(2) implies K=2Td; independent complex arithmetic vs native OEAL
compiler scalar calculation (35 points). Eq5 phase threshold is lower
than −3 dB magnitude threshold (1/(2π√2 Td)). Source nominal timing
2Ts/.1ms and 1.5Ts/.075ms at Ts=50µs yields phase bandwidth582.55/776.73Hz,
not 653/821. Inversion of phase label under this simplified damping assumption
yields effective Td89.211/70.956/42.522µs; not measured latencies, PI tuning
or corrected hardware defaults. Across positive K,Td the Eq3 phase is monotonic
because derivative of denominator argument is positive; source SSM schematic
recovery cannot be captured by this simple approximation. Different source
model/operating point is possible. No author Simulink execution or complete
controller validation.

```bash
PYTHONPATH=src:. python -m benchmarks.huo_source_sim_bode --pdf "$PDF" --out "$RESULT"
PYTHONPATH=src:. python -m benchmarks.huo_source_sim_bode --pdf "$PDF" --out "$RESULT" --verify-only
```
Requires optional PyMuPDF for source raster; native math and PDF identity check
run without PyMuPDF or SciPy. Original measured data absent; full/hardware
acceptance false.
