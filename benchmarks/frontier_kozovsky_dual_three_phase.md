# Kaufmann/Kozovsky dual-three-phase PMSM measurement diagnostic

David Kaufmann, Matus Kozovsky and Franz Wotawa, *Simulation-Based Diagnosis
for Cyber-Physical Systems - A General Approach and Case Study on a Dual
Three-Phase E-Machine*, DX 2024, OASIcs 125, pp. 18:1–18:21,
published 2024-11-26. DOI [10.4230/OASIcs.DX.2024.18](https://doi.org/10.4230/OASIcs.DX.2024.18).
Publisher VOR [PDF](https://drops.dagstuhl.de/storage/01oasics/oasics-vol125-dx2024/OASIcs.DX.2024.18/OASIcs.DX.2024.18.pdf)
21 pages, CC BY 4.0. Exact PDF SHA256
7778c631178219937dc28b7239405f73ce90966a4224712985c6ef216ba2a99f.
Table 1, page 18:10; real data description page 18:11; Algorithm 1 page
18:12. The earlier IECON2022 10.1109/IECON49645.2022.9968364 describes the
machine model; its exact full source has not been obtained and is not this
benchmark target.

Matus Kozovsky, CC BY 4.0 dataset version 1.0, 2024-10-04,
[DOI 10.5281/zenodo.13889418](https://zenodo.org/records/13889418).
Exactly two of 56 records are used; both are labelled healthy and their
nominal dynamometer torque values are **targets**, not measured torque.
Neither author fault-injection method, FMU, author classifier nor hardware
is executed. No raw waveform exported.

## Operator-provided local inputs

- `paper.pdf`: exact publisher PDF above.
- `meta.json`: API metadata from https://zenodo.org/api/records/13889418 .
  Check static DOI, version, license, date, file size and publisher checksum;
  dynamic statistics/metadata counters need not be identical.
- `spd10-5000rpm_flt0z_0NM.mat`: exact 21,868,833 bytes, publisher MD5
  68c12378db1a4c1f8b9599a3d370a4bd.
- `spd10-5000rpm_flt0z_25NM.mat`: exact 23,893,309 bytes, publisher MD5
  c5cd94592549ed56a5fb1b7a0c1fef6d.

The two MAT files are available individually from the Zenodo record.
SHA256 pins are in the CLI; no archive or raw data are added to the repo.
This CLI requires optional SciPy for the MAT reader; no new dependency is
forced on OEAL. Tested with NumPy 2.3.5/SciPy 1.17.0.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_kozovsky_dual_three_phase \
  --source-root /private/kozovsky --out /private/kozovsky-audit
PYTHONPATH=src:. python -m benchmarks.frontier_kozovsky_dual_three_phase \
  --source-root /private/kozovsky --out /private/kozovsky-audit --verify-only
```

The first output directory must not exist; output is published by
same-parent rename on a trusted filesystem. Verify-only recomputes and
checks bytes, not a cached completion claim. Outputs are aggregates only.

## Narrow evidence and negative results

Both exact files have 415,001 samples, nominal 10 kHz, 41.5 s duration,
ref peak 4422.669 rpm. The paper describes 54 s per file and up to 4700 rpm;
the difference is retained, not filled or reconciled. The measured
position ports are sine/cosine, not an independent raw angle encoder trace.
Their norm is near but measurably not exactly one. OEAL Clarke with
measured sine/cosine agrees with the author logged d/q currents; native
Park using atan2 normalizes the basis and produces small additional
difference. Independent arithmetic confirms both. Reject applying the reverse
rotation or reconstructing the third measured phase with a balanced
two-phase assumption: nonzero measured zero sequence/offset remains.
No claim the zero sequence is physical winding current.

Page 18:12, Algorithm 1 line 3 gives nearest-rounded window length
120/(rpm*pole pairs)*3*10000, and the prose says ten pole pairs. Physical
rpm-to-cycle conversion instead uses 60, not 120. Evaluate both and
report actual measured angular cycles. Conditional host policy is nearest
100-rpm bins, stride 100, trailing full window only within one speed bin;
no zero-speed division, no padding, no cross-bin windows. This is not
proof of undocumented original preprocessing. Prefix-square-sum and
independent direct-window RMS agree. Normalization/classifier are not
reproduced. Recorded dq voltages are controller commands rather than
independent terminal waveforms; no motor plant or calibrated shaft torque
model is asserted. Two healthy runs do not validate the paper's
fault classifier or independent hardware experiments.
