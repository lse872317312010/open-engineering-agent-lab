# Sun 2025: source-verified scalar mathematical candidate

DOI 10.1109/TIE.2025.3552258, IEEE TIE 72(10), 9866–9875.
The user-provided final issue PDF has SHA-256
`9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17`.
The private PDF, author figures, and experimental waveform data are not
included, fetched, or redistributed. The transcription
`examples/paper/sun_scoped_math.md` contains only independently derived
necessary engineering equations and scope. The old source-blocked
`cd_sun` and unrelated survey baselines are retained as historical
evidence, not treated as this controller. The separately documented
source-specific `cd_sun_conditional` handoff experiment remains distinct.

Replay uses existing OEAL scalar compiler and the pinned native source
modules, not a new solver. The local PDF and native module hashes and
actual import paths must match. Six archival candidate outputs have fixed
independently reviewed SHA-256 values. Fresh outputs are staged and
admitted only if all six match. The optional verify-only path rechecks
source and native pins plus exact fixed historical bytes, not a mutable
manifest. No post hoc pin refresh is allowed. In the preserved
`scoped-witness.json`, `native_head` denotes the independently reviewed
reference checkout 10e2db07, not a claim of the actual later execution
checkout. The actual native module paths and byte hashes are checked
every run. A different floating-point result needs a new reviewed
evidence version. This is a local trusted-execution-host reference gate.

```sh
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. \
python -m benchmarks.ab8_sun_source_math --source-pdf "$OEAL_SUN_PDF" \
  --output-dir outputs/sun-source-math
# Append --verify-only to verify the existing exact output directory.
```

Page/equation boundaries: p9867 (1–5) physical motor and ultra-local
current slope; p9868 (10–16) explicit old-state two-state ESO, 10kHz,
alpha 3500, repeated discrete pole 0.5. Eq14 uses positive voltage
coefficient while Fig2 diagrams a negative voltage block. Both
signs and opposite-port equivalence are separate scoped branches.
p9869 Eq19 needs caller-supplied k+1 predictions and k+2 target;
Eq20 frame/angle transport is not established. Eq22 perturbation signs
(including q-flux) and nominal parameter notation need independent
interpretation; not silently corrected. p9870 Eq26 has printed
unscaled 2A trigonometric basis, not normalized Park. Fig4/Eq31
use negative high-pass voltage over wd; Eq25 distinguishes d/q voltage
amplitudes whereas Eq32 uses a shared scalar, retained only as an
explicit hypothetical contract. Filter cutoff, startup, polarity,
denominator guard, saturation and PWM load epoch remain missing.

The five compiled models exercise 7200 observer branch steps over
four synthetic sequences; matrix reference maximum error 2.73e-12
in state coordinates and exact opposite-port equivalence. Same
physical +2V under opposite observer coefficient signs can yield
14000 A/s disturbance-estimate difference in a constructed test.
Eq19 endpoint residual <=2.23e-16 A. Eq26 independent basis agrees;
six balanced id=0 sector centers have wd=0, exact singular
arithmetic is rejected. At +/-0.001 rad, |wd| about 0.004 and a
1mV residual perturbation changes the inferred scalar by about
0.25 V. High-pass of speed-times-current is not generally the
product of their high-pass components. Fixed 400rpm and 0.1A
current ripple give a conditional omitted cross-voltage 0.01944 V.
All are narrow mathematical witnesses and not proof of an author
algorithm defect or robustness. The independent audit also distinguishes
physical plant mismatch from changed controller parameter settings.

Base Table I physical source scale: 16 pole pairs, Ls 0.29 mH,
Rs 0.3 ohm, flux 0.1 Wb, 311 V, rated 1000 rpm, 4 kW, inertia
0.02 kg m^2. Friction and full original control/calibration timing
remain unspecified; exact source raw data and independent hardware
experiments are not available. No full native controller, author
numerical experiment or hardware gate admitted by this entry.

## Separately reviewed conditional native followup

Archive SHA-256 `07f8266fdcabec7dbcffcb1e82c1552dc85357cf1020b4726baa5f5f2d94eaa4`
identifies a separate conditional native simulation evidence package; the
primary mathematical archive fingerprint and its exact replay remain unchanged.
Of 15 cases and 983 periods, six complete and nine stop on the declared guard.
Three positive-Eq14 constant-dq-target trials complete with low RMS; two
arbitrary PI baseline trials and one severe alpha-beta trial also complete.
The 400 rpm alpha-beta branch has vector post-step RMS 10.9278116 A vs
terminal-20 RMS 10.1981348 A; they are different statistics, not a matched
source waveform. Independent DOP853 local current error is at most
5.3122e-10 A. The active voltage is the previous staged output, with 13
clip and 15 geometry-invalid events retained. Source nonlinear LPF/VSI
compensation is not applied. This is a conditional hold/port hypothesis,
not the author's complete controller, experimental result, or hardware
qualification. The separate conditional native replay is available with
the same exact locally supplied PDF and native code pins:

```sh
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. \
python -m benchmarks.ab8_sun_native_conditional --source-pdf "$OEAL_SUN_PDF" \
  --output-dir outputs/sun-native-conditional
# Append --verify-only for the existing exact result directory.
```

The 16 previously sealed outputs are independent fixed fingerprints;
the execution-provenance record distinguishes the historical reference
from the verified local Git identity (or unknown). Neither the
registry's fingerprint syntax nor an execution receipt is a signed
attestation, original experimental data, or a scientific admission.

### Original PDF figure geometry supplement
The [source figure diagnostic](frontier-sun-figures.md) independently
verifies exact local PDF path geometry and visible-current statistics.
Different labeled conditions exhibit near-translated plotted paths, and
a table/prose discrepancy is retained. Do not infer raw data identity,
actual measurement schedule, author intent, or misconduct. This
supplement does not change the confirmed source-math or model gates.
