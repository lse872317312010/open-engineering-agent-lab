# Bassani et al. active vibration control, source-bound evidence

Marco Bassani, Daniel Pinardi, Andrea Toscani, Elisabetta Manconi, Carlo Concari,
Electronics 13(17), 3442, 30 August 2024, DOI 10.3390/electronics13173442.
[Publisher VOR PDF](https://mdpi-res.com/d_attachment/electronics/electronics-13-03442/article_deploy/electronics-13-03442.pdf)
CC BY 4.0, 18 pages, direct bytes. [Author dataset](https://zenodo.org/records/11221063)
CC BY 4.0, 10.5281/zenodo.11221063, one 821,375,634 byte 7z archive.
Official MD5 is recorded but not recomputed for the entire object.

The archive is a single solid LZMA2 stream (56 substreams: two XLSX and 54 WAV).
The official byte ranges 0–31, 821310098–821375633 and 32–262175 suffice
to decode header CRC 07b57e5c, decoded-header CRC afa8f24a and first 28,708
byte workbook `650-rpm_experimental_data/Data_analysis_650-rpm.xlsx`,
CRC 7ebf5ed8. Member SHA and exact PDF are required. WAV recordings and
800 rpm workbook were not acquired; no original waveform/dB FFT claim.
The small archive prefix was LZMA2-decompressed only up to the first member,
no audio or author code executed. The data are measured motor vibration,
not music; no audio output provided.

Pure stdlib worksheet XML reads 75 processed numeric cells, 25 recording
IDs and three labels, validates exact center 25 cells against publisher
Table 5(a). Source spreadsheet uses 771/782/793 Hz and column Vd; paper
nominal 769.2/780/790.8 Hz and Eq16/Fig3 q-axis, while Sec1.3 says d-axis.
These are unreconciled provenance/port discrepancies, not proof of author
error. Table 5 caption says torque but Sec3 defines measured Y acceleration
level. The reported best 650 rpm row K=.07, phase=0 is file rec_p38.wav;
sidebands only −1/−0.5 dB. Workbook is processed data, not independently
acquired hardware and not a raw waveform validation. 800 rpm Table 5(b)
is direct VOR table, not workbook verified.

The single-phasor model |1+h K exp(j phi)| squared is an independent
conditional diagnostic, not an author controller. Train by power-ratio least
squares on 20 nonzero-phase points, hold out all five zero-phase values at
each speed. Deterministic 2D grid refinement; unconstrained three-parameter
linear fit power closure failure and negative powers retained. Best published
ratios use 20 log10(amplitude), not 10 log10(amplitude). Positive measured
dB rows are retained.

Eq16/17 compiler generates dimensionless modulation on q-axis, while native
PMSM fixed-speed perturbation uses source R=8.2 mΩ, L=32 µH (assumed dq
isotropic, not independently identified), p=4, PWM 10 kHz; 700 Hz current
loop is source claim. A conditional 1 V sinusoidal perturbation is used because
modulator voltage conversion, PI gains, baseline torque ripple and original
mechanical plant are unavailable. Flux/inertia placeholders cancel in
differential fixed-speed response. Existing OEAL stationary-hold electrical
integrator is independently compared against exact complex ZOH recurrence.
6 x 1200 holds (q/d/incorrect electrical-angle multiple at each rpm), 7200
compiled Eq17 samples. Source printed torque p factor and amplitude-invariant
Clarke scaling are not reconciled; report current only rather than infer
physical torque. No author MRAS/speed loop, vibration transfer, original
closed loop or independent hardware acceptance.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_bassani_avc /absolute/source > result.json
OEAL_BASSANI_SOURCE=/absolute/source PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_frontier_bassani_avc.py
```
