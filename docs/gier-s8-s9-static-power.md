# Gier S8/S9 static power and loss conventions (existing fixed24)

Target DOI 10.3390/en17236096 exact CC-BY PDF 3,863,038 B
SHA4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763.
Companion DOI 10.3390/en17194796 exact prior online source, official original
supplement ZIP 9,556,860 B SHA d1d1df8c2da700e2536567fbd2ea1d05bb8bba72e7dead7308c66ad37589b35a.
Companion PDF binary not claimed. S8.xlsx 5,557,638 B SHA
615b0d43d23b75312457ad93ebc753498c5956af6ef30fc2b8343bca9d35534c,
S9.mat 4,598,272 B SHA
374f4c8583329dda4d0f872480267111f29b5fe96455a55ec41ee8de05d4534d.
No author code execution or raw source redistribution.

Distinct from previous S6 lossless table and original Q1–4 measured rows,
S8/S9 describe the same **loss-containing static design data**, not independent
experiments. All 71 matrices exactly numeric equal, 572,938 cells, no NaNs.
Two kT Units differ only in spreadsheet literal CR escape vs MAT CRLF;
blank units for Phase_Advance/Power_Factor retained, not inferred. Explicit
source column unit labels rpm, Nm, W, %, peak and RMS A/V, flux mVs,
frequency Hz, drive-cycle seconds. S7 optimization intentionally deferred.

Across 8,550 static points, 8,170 strictly positive speed/shaft torque/
terminal power >1e-9 W permit efficiency ratios (both denominators guarded).
The 380 exceptional points remain in all undivided comparisons. Counts
overlap: 113 negative shaft torque, 50 zero speed, 331 terminal <=1e-9 W
(218 exact zero, 113 tiny positive, none negative), 193 negative Idc,
217 negative electromagnetic power. No source row discarded or imputed.

Positive domain: signed Pshaft=omega_m*T max 2.91e-11 W, electromagnetic
power same, Pterminal=1.5(vd*id+vq*iq) max 4.37e-11 W, Pdc=Vdc*Idc
max 1.46e-11 W, Pterminal-Pshaft-TotalLoss max 1.68e-11 W, eta as
100*Pshaft/Pterminal max 2.85e-14 percentage points. Source peak/RMS and
phase magnitude identities agree; the equal line/phase current and sqrt3
line/phase voltage hypotheses are numerical table correspondences, not
independent winding-topology evidence. Total loss component sum exact all
8550. Copper AC/DC, iron stator/rotor and mechanical windage/friction
component arithmetic retained.

Across all rows raw signed Pshaft misses 113 (max144.68 W); max(omega*T,0)
matches numerical source, conditional output convention only. Signed DC
power misses217 up to11.711 W; clipping that negative power still misses24
up to2.80474 W. dq terminal misses266 up to17.991 W; terminal-minus-loss-
shaft misses330 up to472.422 W. Source Frequency at zero mechanical speed
0.066667Hz (positive p4 exact); conditional 1rpm floor matches but source
implementation unknown. Positive-domain terminal-minus-electromagnetic-
copper-only split has residual max0.353246 W, unknown origin, not forced
closure. Wrong RMS-as-peak/omega_e as mechanical and omitted loss negatives
retained. No physical energy violation, source optimizer or author error
inferred.

Existing OEAL compiler stateless four power outputs, 8,550 rows, exact
scalar identity and independent balanced inverse Park/Clarke phase power
max 4.37e-11 W. Compiler period is a placeholder; no executed plant steps,
dynamic clock, or integrated energy. 22 labelled drive-cycle points
0..140s with pointwise P=omega_m*T max3.638e-12 W; **no interpolation or
time-energy integral**. S8/S9 same data, not actual hardware or independent
science acceptance. No S7 optimization, S6/Q1–4 replay or new ID.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.gier_s8_s9_static_power \
 --pdf /private/source.pdf --companion /private/fem.zip --output /private/fresh.json
OEAL_GIER_S8_PDF=/private/source.pdf OEAL_GIER_S8_COMPANION=/private/fem.zip \
 PYTHONPATH=src:. python -m unittest discover -s tests -p test_gier_s8_s9_static_power.py
```

Optional SciPy/openpyxl exact source reader; true minimal source-free tests.
Two full source results byte-identical. Initial synthetic test used exact
floating equality between mathematically same omega construction and exposed
one-ULP rounding; changed only assertion to 12 places, no numeric source
result change. Normal 3/3; minimal 2/2 + expected optional source-reader skip.
