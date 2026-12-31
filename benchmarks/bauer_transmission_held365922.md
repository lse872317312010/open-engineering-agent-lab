# Bauer new held-out validation condition 365922

DaRUS DOI 10.18419/DARUS-4454 v1.1, Christian Johannes Eugen Bauer
(2025), CC BY 4.0; related article DOI 10.1109/ICIT63637.2025.10965256,
author arXiv:2609.29112v1. Official metadata snapshot 245 entries
(224 identification, 19 validation, 2 scripts). Exact original CSV ID
365922, +500Nm, +0.0873rad/s, 30.3°C, 143945 rows, 5,750,009 bytes,
published MD5 and SHA verified. Selected from metadata before prediction,
not in previous 15 source files. Actual load-equivalent angle span
6.283169599rad with 447 non-increasing adjacent samples. Source defines
theta=motor angle /185; data repository calls it input-side position.
Use the published reduced angle definition; no alternate unit conversion
or claim about absolute timestamps. No raw public export.

Regeneration was on the same exact 12 original training files from
the prior private source ZIP, original unchanged summarize/fit_models,
no reading old validation records or coefficient tuning. The artifact
was frozen **before** prediction of 365922:
SHA256 03d17fa2ee183f528736b904de32447653079b6a8357cc0a828f022ed109ce86,
56194 bytes, original prevalidation runner SHA
f8723dd4525ba60f8791c3a5828747eb6301145ba662431f82a6aea3c5c5d540.
This is regenerated, not a historical coefficient hash. The prevalidation
runner snapshot and frozen private artifact are independently retained;
the final runner reports the actual first-run guard failure rather than
raising without an aggregate. Its train subcommand generates a new
receipt with its own runner identity; this cannot replace the exact
historical freeze required by validate. No fit was altered. A second
read of only nearest original training record is descriptive comparator.

**Primary result:** inside selected calibration hull but existing
PeriodicModel rejects one condition due to negative amplitudes, zero
qualified native TE outputs. Harmonics 13 and 276 predict
−4.953243e−8 and −2.931725e−8rad. Closest standardized training point
366057 (+1000Nm/.0873rad/s/27.6°C, distance .643118) measured FFT
+2.116425e−7 and +1.171797e−6rad; differences −2.611750e−7 and
−1.201115e−6rad. Nearest predicted model values were positive.
Guard precedes phase/angle evaluation; not 65 independent failures.
No correction, clipping, retune or native admission. At fixed
condition, diagnostic coefficient-component arithmetic parity
8.88e−16 (mixed numeric units), sufficient derivative lower bound
0.00538383 only for offline signed-amplitude expression, cannot
override negative amplitude guard. No global passivity proof.

Offline diagnostic-only source-like model centered RMSE .0195508mrad
versus source centered RMS .0318203mrad; full RMSE .133386mrad with
offset error .131946mrad. Literal printed phase .0353159mrad and wrong
double ratio .0342101mrad. Single-trial own Fourier fit .0145718mrad
describes same measured trial, not out-of-sample prediction. Separate
direct/LS branches retained in aggregate, not qualified native outputs.
Offset never applied. No completed joint dynamics, author full data
reproduction, independent new hardware or author error finding.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.bauer_transmission_held365922 validate \
  --frozen /private/frozen.json \
  --frozen-sha 03d17fa2ee183f528736b904de32447653079b6a8357cc0a828f022ed109ce86 \
  --metadata /private/metadata.json --trial /private/validation-365922.csv \
  --archive /private/prior-train.zip --out /private/fresh.json
```

Trusted reviewed interpreter/checkout, private nonconcurrent source and
output. Exclusive atomic result publication; verify identical result by
separate fresh output and comparison. No public input/artifact publishing.
