# He Eq9 four-row FFRLS confirmation

Exact source DOI 10.3390/s26031072, publisher PDF
SHA-256 f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e
(23 pages, page 7 Eq9 visually reviewed; CC BY). Existing reviewed
transcription and existing generated four-row model are separately pinned.

```bash
PYTHONPATH=src:. python -m benchmarks.confirm_he_ffrls \
  --source-pdf /private/source.pdf --output /private/fresh
```

80 intermediate equations, 20 arbitrary positive-definite correlated
covariance states and 96 existing OEAL native-acquired periods (84 accepted,
12 frozen), independent rational information-matrix inversion for each
arbitrary block, and independent numerical information form for each of the
384 native-input scalar substeps. Exact rational inversion is a local
reference for sampled cases, not a universal theorem. Explicit wrong-prior
gain, wrong repeated forgetting and wrong skip inflation comparisons;
strict reviewed input fields and schedule. Existing generated model and
native acquisition are reused, not replaced. A separate source PDF wrapper
checks exact paper bytes before running and produces fresh immutable
EvidenceLib evidence and private CSVs.

The scalar Eq9 is source-backed; four serialized rows, covariance prior,
forgetting frequency, gate treatment and independent regression design
remain fixtures. This does not certify authors' exact FFRLS input schedule,
the printed regression, physical sensing/actuation timing, successful
three-parameter identification, FOC binding, original author experiment
or hardware. No changes to legacy shared CLI/confirmation.

The fixed publication profile now also requires the exact reviewed input
sequence digest at its direct confirmation entry, before replay. Arbitrary
mathematical witness cases remain separate; a modified host sequence is not
the reviewed publication case, even if shape and tolerance checks pass.
