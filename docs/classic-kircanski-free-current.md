# Kircanski 1997 Fig15/16 unrestrained limit diagnostic

Exact authorized original PDF 8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6.
Original Fig15 position traces label five current commands 1/1.5/2/2.5/3A; output-scaled rotor
velocity is derived from two selected columns of those traces, not noisy velocity glyph centers.
Original Fig16 plateau current trace medians are separately read over a broad time window.
Poppler render pages18-19 at 145dpi, calibrated 1160×1559 raster; position y span513px→180°,
x297px→.297s; current y538px→4A. Actual graphic centers are retained in aggregate,
not raw author measurements. Current association by sorted plateau, source same step experiment;
±3°/s and ±.06A graphical boxes, not formal sensor errors. The bands avoid isolated impulses,
so not current waveform accuracy. No exact synchronous raw current/speed measurements.

Source wave-generator Jmw=8e-6 kg m², Bmw=.00064 Nm/(rad/s), positive Coulomb .008 Nm;
source Jc=.013, N=50. Rigid free lumped surrogate J=Jmw+Jc/(N+1)^2, source plotted
rotor speed divided by N; actual nonlinear compliance omitted. Fit effective Kt and positive
Coulomb only on three low-current display pairs, not claimed true motor values. Four 6000-step
native constant measured-current branches per point (center, endpoints, source Coulomb only)
are compared to independent exponential. Higher two holdouts are never refitted. Fixed-fit
intervals overlap calibration but not held high-current slopes. Also sample all 64 corners of
training readback boxes and both held-current endpoints; ranges are discrete sampled sensitivity,
not rigorous continuous uncertainty bounds. 2.5A source overlap becomes ambiguous; 3A remains
outside sampled range; do not assert a global exclusion.

Eq1 limits |i| using min(Is,(Us−Kb|ω|)/rm), source nominal 3A→about2.6A above250°/s.
Three positive parameter-ratio hypotheses reproduce the same measured 3A plateau cap but
give distinct saturation onset and no-load speeds, so original Us/Kb/rm are not identified.
The magnitude-only expression becomes infeasible beyond its no-load speed; the separately
derived ideal signed steady voltage constraint still allows negative regenerative current in
the illustrated range. This is not actual amplifier regeneration, full model admission, hardware
validation, or author error. No actual high-speed experiment.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_kircanski_free_current \
 --source-pdf "$OEAL_KIRCANSKI_PDF" --out kircanski-current.json
```
