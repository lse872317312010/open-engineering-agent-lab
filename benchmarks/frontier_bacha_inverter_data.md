# Bacha measured inverter data integrity diagnostic

Abdelkabir Bacha, Ramzi El Idrissi, Khalid Janati Idrissi, Fatima Lmai,
*Comprehensive dataset for fault detection and diagnosis in inverter-driven
permanent magnet synchronous motor systems*, Data in Brief 58, 111286 (2025),
online 9 January 2025, DOI [10.1016/j.dib.2025.111286](https://doi.org/10.1016/j.dib.2025.111286).
VOR HTML: https://pmc.ncbi.nlm.nih.gov/articles/PMC11791249/, Tables 2–4.
The article is CC BY-NC 4.0. PDF byte identity has not been verified.

Author dataset [DOI 10.5281/zenodo.14482932](https://zenodo.org/records/14482932)
is CC BY 4.0. The landing page reports version 2.0 while naming its file
PMSM-inverter-fault-diagnosis-3.0.zip; both are retained, not conflated.
Exact downloaded archive 1,058,798 bytes, publisher MD5
828b25aa7fc9247614634d501956a16b, SHA256
88d8940ef9606fbb2aaec888e5b08596fe618600e83879fbaf7dfe8763cd6e83.
The CLI checks identity, exact archive inventory/CRC and each selected
member; it never extracts files or runs the author's code. Obtain the
lawful exact archive locally; do not include the archive or raw telemetry
in the OEAL repository or outputs.

Run from the trusted checkout:

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_bacha_inverter_data \
  --archive /private/PMSM-inverter-fault-diagnosis-3.0.zip --out /private/bacha-audit
PYTHONPATH=src:. python -m benchmarks.frontier_bacha_inverter_data \
  --archive /private/PMSM-inverter-fault-diagnosis-3.0.zip --out /private/bacha-audit --verify-only
```

The first output directory must not yet exist; rerun with verify-only
to recompute it and check exact bytes. Outputs include aggregate diagnostic
results and receipt, no raw data. No service, network or hardware run.

## What was independently checked

The paper documents a nominal 15 V, 10 rad/s PMSM drive and 10 Hz
telemetry. All 10,892 raw ADC rows in nine contiguous class blocks match
the combined CSV and all nine individual acquisition logs. Publication
Table 2 counts and Table 4 rounded summaries match. A reviewed technical
transcription of Table 3 and exact pinned conversion script drives the
existing OEAL scalar compiler. An independent vectorized arithmetic
reference and the separate author processed CSV confirm the finite
domain and numerical values across seventeen derived channels. Host
validates the 10-bit code domain, NTC nonzero endpoints and singular
ratios; host calculates logarithm, absolute numerator and extrema.

The result reproduces the **authors' calculations**, not successful
calibration, fault detection, a dynamic inverter, or independent hardware
verification. Keep these warnings:

- 10,856 rows yield negative converted bus voltage; none is between
  14 and 16 V despite a nominal 15 V bus. Do not reinterpret voltage sign
  or infer a new offset without source calibration.
- Standard ACS712 conversion and alternative Arduino conversion use
  different slopes and zeros; neither is established as physical truth.
  The sensor metadata says 1 kOhm NTC/divider, but paper/script use
  10 kOhm. No calibration correction is invented.
- 21 singular current-imbalance denominators, 14 singular DC normalization
  denominators (each of two phase channels), and 9,663 negative
  finite signed imbalance results are retained. The paper's AC-power
  expression is a surrogate, not three-phase real power.
- Processed timestamps are index-generated, not actual acquisition epochs.
  The nine individual time-of-day logs preserve timestamps: median within
  each log is 101 ms; F6 has 37 duplicate intervals and 3,921 ms maximum
  gap. No physical derivative or PWM timing claim. Deliberate cross-class
  gaps and one acquisition block per class mean no independent run-level
  holdout; processed rolling means cross 72 rows and first differences 8
  class boundaries. These are not acceptable cross-run sensor histories.
- No switching-frequency waveform or calibrated electrical/thermal plant
  is present. The scope is static offline data integrity and reproducibility,
  with no physical model, dynamic control-loop or hardware acceptance.
