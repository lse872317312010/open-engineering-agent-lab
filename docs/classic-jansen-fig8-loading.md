# Classic 5.5 Jansen/Lorenz Fig8 locked-rotor loading audit

Exact authorized institutional periodical copy, IEEE TIA 31(2) 240–247,
DOI [10.1109/28.370269](https://doi.org/10.1109/28.370269), [institutional archive](https://minds.wisc.edu/items/a04a198c-7e4f-4abf-96e1-e29c2aff52f1).
Local PDF 806131 bytes SHA256 a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34.
No redistribution license assumed; source image/PDF not distributed.
Source p245/PDF page6 Fig8 measured locked rotor, 60Hz excitation, 1 and 14 A rms
stator d-axis only, physical modification #1 open+closed slots and #2 remaining
slots opened as source discusses. Distinct from Fig10 lower-excitation frequency
modulation scale comparison and Fig12/13 high-frequency sampled observer.

Exact 3 px/PDF-point grayscale raster, crop x130:950,y140:1400.
Selected four visible marker neighborhoods per trace (filled/hollow square)
at 60/140/240/320 electrical degrees (two high/low representative pairs, not
whole plot extrema). Marker neighborhoods visually reviewed, verified ink
presence, ±5 vertical pixel guard includes calibration/selection/marker size.
Modification #2 close markers and both #1 heavy low/high guards overlap;
do not infer exact angles of extrema or distinguish near-equal source curves
beyond bounded marker interpretation. Source ordinate is terminal impedance
magnitude, not directly measured inductance or known complex phasor.
Average lower-angle and higher-angle pair boxes; calculate (high−low)/(high+low)
as scalar representative modulation index, lower clamp 0 where intervals
overlap. This is not full curve Fourier coefficient, SNR or parameter estimate.

Modification #1 1A ratio [0.37753,0.45120], 14A [0,0.11340]; possible heavy/light
ratio <=0.30038, nonoverlap under selected guards. Modification #2 1A ratio
[0.03695,0.08621], 14A [0.02850,0.07601], heavy/light [0.33064,2.05732];
overlap consistent with relative load-insensitivity but not proof equal.
Do not claim exact load-invariance or zero heavy-load modulation.

The existing OEAL Jansen *lossless ideal HFI* generated component is invoked only
as normalized scalar magnitude-ratio arithmetic at allowed 500Hz, 1V normalized,
effective pseudo-inductances Z/(2π500), **not the original 60Hz experiment or a
physical 500Hz impedance extrapolation**. Source 60Hz guarded input rejects.
Independent reciprocal-axis admittance ratio agrees at same phase, but two
hypothetical passive positive R/L phasor sets with identical axis magnitudes and
common45° vs30°/60° phase produce distinct complex sequence ratios. E.g.
mod1 heavy scalar center .04467 -> complex ratio magnitude .27163, phase79.85°;
mod2 heavy .05226 -> .27297, phase78.16°. The original measurement supplies no
axis impedance phase, so this is a non-identifiability witness, not actual
measured estimator error. No source dynamic observer, rotor speed, raw
impedance/phase records, or independent hardware verification.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_jansen_fig8_loading --source-pdf /authorized/paper.pdf --out /fresh/result.json
OEAL_JANSEN_PDF=/authorized/paper.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_jansen_fig8_loading.py
```

Optional PyMuPDF only for source rendering. Normal and minimal environment
can run model ratio and phase-ambiguity tests without SciPy. Scientific and
hardware acceptance remain false, no online access in CLI.
