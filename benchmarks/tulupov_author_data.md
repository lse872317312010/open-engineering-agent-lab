# Tulupov 2026: exact author-data, scoped static torque benchmark

This optional offline benchmark uses existing OEAL algorithm-model compilation,
not a new motor/plant solver. No author files or author code are supplied in
the repository. The exact seven locally supplied source files are byte-pinned
to the author's v2.0.0 release (SHA-256 and Git blob SHA-1); Python is read as
source text and never run. The public author repository and citation identity:

- https://github.com/oncominglane/control_oriented_torque_model_for_IPMSM_drives/tree/v2.0.0
- Data package DOI: https://doi.org/10.5281/zenodo.21826940 (CC BY 4.0 dataset,
  Nikolay D. Tulupov, Dmitrii A. Kanurin, Sergey K. Makov, Alexander M. Tishin).
- Related preprint DOI: https://doi.org/10.5281/zenodo.22767461 (v1.0 metadata).
  The actual preprint PDF bytes and equation numbering have not been verified;
  formula provenance is the exact author source code transcription instead.

From the repository root, with the existing dependencies, no MATLAB, SciPy,
network or author notebook execution is needed:

```sh
PYTHONPATH=src:. python -m benchmarks.tulupov_author_data \
  --source-root /authorized/local/author-v2.0.0 \
  --out /existing/parent/tulupov-result --trace
```

The source root must contain the original LICENSE, README.md, src/cotm.py and
four CSVs matching the exact names/hashes in the module. The output directory
must not exist; its parent must exist. Optional trace is 797 rows. Blank
guarded output for a rejected row is intentional; offline diagnostics are
NOT valid torque predictions outside the fitted domain.

Reference baseline: OEAL 0d39f657a69a3bf1e8d756443e76484cdebed855. The scalar
model is stateless; compiler period 1 s is a convention, not a physical
sample period. The unit schema stores dimensionless torque over 1 Nm; the
guarded host adapter interprets the output as motor shaft Nm. 372 calibration
rows, 18 q slices, centered OLS plus scaled QR with factor 6. Holdouts are
396 cross-speed, 15 random, 14 MTPA rows. Calibration hull is checked against
all calibration points and every vertex on every replay. Positive Iq only,
finite inputs, 1e-8 A numeric edge tolerance within the rectangular limits.
No reverse-quadrant extension, voltage/thermal constraints, or speed input.
Speeds are experimental conditions, not evidence of a continuous envelope.

Expected replay: 797 rows, 22 rejected outside hull, 775 compiled scalar
evaluations, scalar-vs-independent expression 0 Nm in the reference environment.
Cross-speed offline RMSE 1.145728 Nm (inside 376 points: 1.142805 Nm).
Random 1.328107 Nm; MTPA offline 0.590596 Nm (inside 12: 0.630362 Nm).
Author torque is processed motor-shaft torque. For 768 map rows, output shaft
torque divided by 9.765 matches motor-shaft torque within ~5e-10 Nm and speed
conversion matches exactly. This is not new hardware data or air-gap torque.
The author firmware comparison is only to values in the supplied CSVs, not
a reimplementation. The preprint figures/exact numerical claims remain open.
Scientific acceptance, native closed-loop verification and independent hardware
validation remain false.

Fast checks:

```sh
PYTHONPATH=src:. python -m unittest tests.test_tulupov_author_data -v
OEAL_TULUPOV_SOURCE_ROOT=/authorized/local/author-v2.0.0 PYTHONPATH=src:. \
  python -m unittest tests.test_tulupov_author_data -v
```

The exact-data test is skipped when the source root is not supplied. With
source data, it verifies repeated byte-identical reports/trace in the same
environment and rejects a one-byte cross-speed tamper without publishing
output. Other tests cover negative/outside/nonfinite inputs before invoking
the compiler, both identity hashes, missing source, and failed replay. The
file identities do not attest a hostile host, mutable directory races or a
different numerical environment; use a reviewed checkout and trusted Python.
