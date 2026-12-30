# Explicit fixed LC source confirmation publication

Preserve the existing common legacy CLI and paper_confirmation verifier
byte identities. This checkout-local wrapper publishes the reviewed
li-lc-zoh-predictive-fixed-recurrence confirmation using existing
EvidenceLib, not a new registry or generic command execution.

```sh
PYTHONPATH=src:. python -m benchmarks.confirm_li_lc_predictive \
 /private/lc-native-output/table_zp/model.json \
 --source-pdf /private/exact-authorized-source.pdf \
 --output /private/fresh-lc-confirmation
```

Requires the exact publisher PDF (DOI 10.3390/en18112894, 23 pages,
7,597,228 bytes, SHA e68b71e3c2a7ef31fc53218224732f0bae849f7b390110c3ebf0b4bd565bb06c)
and the actual reviewed nominal canonical generated model
5168cf60eced987bc9442b1a6cdc7b692d2de7b20447aabbdf62eea3a8328ea9.
The existing archive serialization SHA is
726d5bf3f2f14d59bc3570746915edf07cae507740547ac1b62908fba68f0218.
Canonical identity is checked strictly; actual supplied byte hash is
recorded separately. PDF and model aliases, incorrect source, altered
or wrong model, and existing/linked output are refused. This is a
source bytes identity check by the wrapper plus the actual common
recurrence candidate, which remains anchored in the reviewed bundled
HTML mathematical transcription. It does not claim automated extraction
or verification of the PDF by the common profile.

Only the fixed 10 kHz ZOH predictive Eq22/23/31 observer, tracking and
state feedback model is admitted. Exact 18-equation, 20-total-coordinate
scoped affine proof, independent matrix derivation, arbitrary-state and
sequential checks remain in the explicit confirmation implementation.
No native integration, sensor-port/held-voltage, physical timing,
DC bus/PWM, author firmware, physical plant or hardware validation is
claimed.

New operator-local directory contains independent-cases.csv, trace.csv,
confirmation.json, and the existing canonical ledger/<digest>.json.
Both CSV hashes, canonical model/transcription identity, PDF identity
checked by wrapper, actual model-file SHA and wrapper code hash are
bound in the existing immutable ledger. Same-parent staging verifies the
ledger and report before publication. Exact deterministic results in a
fixed environment; any existing output is never rewritten. No source
PDF/model/trace is distributed through the repository.

Tests use OEAL_LC_CONFIRMATION_ARCHIVE and OEAL_LC_CONFIRMATION_PDF.
They exercise exact real source/model, repeated deterministic ledger,
prior-output preservation, model/source alias or tamper rejection and
legacy common verifier/CLI byte pin preservation, under normal and
minimal dependencies.
