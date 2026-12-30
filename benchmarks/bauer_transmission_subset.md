# Bauer transmission-error subset: local, source-pinned static benchmark

This benchmark replays **15 exact original author CSVs**, not the full paper.
Original article: Bauer, Kamm, Dzubba, Steinle, Lechler, Verl,
[IEEE ICIT 2025 DOI 10.1109/ICIT63637.2025.10965256](https://doi.org/10.1109/ICIT63637.2025.10965256);
author version [arXiv:2609.29112v1](https://arxiv.org/abs/2609.29112v1).
Data: Bauer, Christian Johannes Eugen (2025), [DaRUS DOI
10.18419/DARUS-4454](https://doi.org/10.18419/DARUS-4454), version 1.1,
CC BY 4.0. The source manual transcription is not a verified publisher PDF digest.
The dataset has 224 identification and 19 validation measurements. This subset
uses 12 positive-direction identification files and 3 separate original positive-
direction validation files. Each has a full load-equivalent revolution. The
manifest pins 61,001,326 original bytes and 1,559,099 rows; it never downloads a
file, executes author MATLAB code, or writes raw data into the repository.

Supply the exact **original CSV format** (not the Dataverse generated .tab
version), in the source's identification/ and validation/ directories, matching
the filenames, original byte lengths, registry MD5 and independently checked
SHA-256 in module MANIFEST. Extra files are ignored; all required byte identities
are verified before any parsing. Registry file IDs and exact names in MANIFEST
permit the operator to retrieve only these files independently. Use a trusted
interpreter, trusted checkout and private input/output directories.

```sh
PYTHONPATH=src:. python -m benchmarks.bauer_transmission_subset \
  --source-root /authorized/local/DARUS-4454-v1.1 \
  --output-dir /existing/private-parent/bauer-subset-result
PYTHONPATH=src:. python -m benchmarks.bauer_transmission_subset \
  --source-root /authorized/local/DARUS-4454-v1.1 \
  --output-dir /existing/private-parent/bauer-subset-result --verify-only
PYTHONPATH=src:. python -m unittest discover -s tests -p test_bauer_transmission_subset.py -v
```

The stateless compiler evaluates 20 separate Eq4 amplitude/phase polynomial
components and one offset component using the original train-only scaled
quadratic basis. Trigonometry remains explicit host math because this compiler
does not implement trig. Alternative branches include literal printed Eq6/7
TE argument, independent position-domain phase, direct least-squares Fourier
coefficients and least-squares amplitude/phase. Source-like FFT uses nearest
frequency bin and explicit training-only circular alignment, not an assertion
about an unprovided author phase-unwrapping implementation. Independent direct
DFT at three representative bins and QR fitting check implementation arithmetic.
The estimated DC offset is diagnostic only, never compensation. The source's
reported offset-excluded metric and full error are both retained. Positive
velocity and selected convex calibration hull are required; host model rejects
nonfinite inputs, negative amplitude and nonpositive local kinematic derivative.
No extrapolation guarantee or continuous-domain passivity certificate.

Source Eq1 defines TE=q−theta with theta=motor_angle/185. Existing OEAL native
joint terms use a single sinusoid in raw motor angle, not the Bauer Fourier
model. A future native interface must use delta=motor_angle/185−q+periodic_TE
and slope=1/185+d(periodic_TE)/d(motor_angle), with measured torque/velocity/
temperature and separate compliance. The benchmark does not wire that model
into native dynamics, does not claim closed-loop or original full paper
reproduction, and does not produce new hardware measurements. Author offset-
excluded validation mean for all positive-direction cases was 0.0240 mrad;
the independently reproduced partial subset is about 0.028 mrad. Full metric
is about 0.051 mrad because of predicted offset error.
