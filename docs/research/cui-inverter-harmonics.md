# Cui §5.1 inverter-generated harmonic gate

Source: DOI 10.3390/act15070356, VOR CC BY 4.0 (private exact local source). Tables 3/4, Figs 12–14: 200 rpm, seven pole pairs, 1000 N·m, 560 V, 100 µs PWM, 5 µs dead time and 2 V drop.
The source current THD is 6.32 / 2.19 / 1.06%; fifth 5.44 / .78 / .18%; seventh 1.39 / .19 / .12%.
Torque peak-to-peak is approximately 100 / 40 / 30 N·m; torque THD 4.02 / 1.20 / .86%; sixth 3.60 / .58 / .11%.
These are source readings, not admission targets.

## Conditional model

Fixed-speed ideal PMSM, amplitude-invariant Clarke/Park, electrical frequency 23⅓ Hz. The reference 59.52381 A is derived from nominal torque and flux, not recovered from the source. PI bandwidths 100/300/500 Hz are fixed before outcomes (Kp=Lωc, Ki=Rωc); no fitting. Decoupling uses ideal R/L/flux. The reported iron-loss resistance convention, exact PI/fuzzy regulator, PWM switching/ADC epochs, raw traces and FFT convention are not known, so none are reconstructed.

The frozen sample-sign average voltage error is 560 V × 5 µs / 100 µs + 2 V = 30 V per phase. Ideal centered common mode, radial dq limit 560/√3 V, separate command and applied pole clamps at ±280 V. Actual modeled stationary αβ voltage is held throughout each PWM interval. Native OEAL electrical RK4 uses four substeps; independent exact complex-state recurrence checks each same input hold. This is not switching-level deadtime or a hardware result. Matched model cancellation beginning .4 s is only a self-consistency test. Previous compensation sign, wrong sign, previous plant sign, start-vs-midpoint voltage angle and .8 reference-limit are negative/conditional branches. The normal reference limit is 1.25 times the derived reference; neither limit is paper evidence. No padding after a doubled-reference guard.

Before [.1,.4) and after [.5,.8) each contain 3000 samples, exactly seven electrical cycles. Current THD uses orders 2–25 normalized by fundamental; torque uses 1–25 normalized by DC, which may differ from source convention. Exact-frequency DFT checks selected FFT harmonics. Noncoherent 2800-sample nearest-bin analysis and mixed ADC phases (phase A present, B stale, C synthesized by KCL) deliberately test wrong measurement/FFT epochs. The actual matched phase C is preserved. Compare source metrics without fitting or asserting original waveform recovery.

Run:
`PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.cui_inverter_harmonics PDF --out NEW_PRIVATE_JSON`
The output is exclusive and atomic; verify-only recomputes and compares bytes, with exact source, runner and native dependency hashes. No public source/raw evidence or hardware/publication gate upgrade.
