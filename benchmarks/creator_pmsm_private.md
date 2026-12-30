# CREATOR PMSM private noncommercial research diagnostic

Article Muetze et al. COMPEL 44(4), 392–410, 2025,
https://doi.org/10.1108/COMPEL-11-2024-0462. Dataset by Dhakal,
Heidarikani, Muetze and Seebacher, TU Graz repository
https://doi.org/10.3217/sns1d-77m43, v1 (2024-11-04). The exact
repository-deposited 17-page author manuscript is dated 2024-11-04,
not the journal Version of Record.

Dataset rights are **CC BY-NC 4.0** according to official metadata,
outer README and inner ZIP README. This optional local-only diagnostic
is restricted to operator-authorized private noncommercial research.
Commercial use requires applicable additional rights. No data files
or fitted coefficient tables are distributed or committed. The local
aggregate output is not a public report or authorization for commercial
use. Do not publish or redistribute the source, local analysis or outputs
from this CLI absent a separate rights review.

Use trusted private directories and Python. Source root must contain:

- PM_synchronous_motor.zip (12,555,471 B)
- CREATOR_Machine_Data_2024-11-04.pdf (2,088,845 B)
- README.md (892 B)
- metadata.json, official record metadata at
  https://repository.tugraz.at/api/records/sns1d-77m43

The operator acquires files separately; the CLI has no network code.
Exact length, SHA-256, and MD5 of all three data files are pinned in the
module. Metadata counters can vary; record DOI, date/version, public
file access, rights and official entry lengths/checksums must match.
The ZIP member inventory, bounded uncompressed bytes, duplicate/path
traversal, unsafe members and CRC are checked, then only selected table
members are read; no archive extraction, JMAG, author code, or FEA.
The 2D JMAG project in the source is not executed.

From OEAL root (existing dependencies only):

```sh
PYTHONPATH=src:. python -m benchmarks.creator_pmsm_private \
  --source-root /authorized/local/creator --out /private/existing/newdir \
  --noncommercial-research
PYTHONPATH=src:. python -m benchmarks.creator_pmsm_private \
  --source-root /authorized/local/creator --out /private/existing/newdir \
  --noncommercial-research --verify-only
```

Output target must not exist for normal run; parent must exist. The CLI
atomically writes result.json, containing aggregate diagnostic metrics
only, and receipt.json, containing identity and output hash. Verify-only
recomputes and compares exact bytes/inventory without writing. Determinism
is tested in the same numerical environment, not asserted across BLAS
versions. File hashes cannot attest hostile hosts or concurrent mutation.

## Evidence scope

Existing OEAL native PMSM parameters and transforms are reused, with source
identities pinned to the reference base 6fa721e0b65d97e465d37c390f553f6ec1617ab6.
Measured LCR resistance, FEA-derived Ld/Lq, author table flux linkage and
mechanical data are *not* all measured parameters; no actual flux map is
available. Two pole pairs are inferred from stated speed/frequency. The
open-circuit electrical equilibrium checks model consistency, not controller
operation. It neglects viscous friction for this electrical check only.

The measured 2000 rpm back-EMF record has 7681 rows. First electrical cycle
(3840 U-phase samples) provides phase origin and amplitudes; direction is
selected using training three-phase data only. The subsequent 3841 three-
phase samples are held out **within the same recording**, not independent
acquisition/hardware. Both phase-order hypotheses are retained. Native
inverse Park/Clarke compared to independent sinusoidal expression must agree
numerically. Independent 6k±1 harmonic regression is a scoped waveform
diagnostic, not a native nonlinear flux model; its fitted coefficient table
never leaves memory. Source nominal magnetic flux/linkage vs measured
fundamental discrepancy is retained. Separate aggregate cogging measurements
and calculated iron-loss difference checks retain mismatch/alternative
friction choices, without claiming original processing reproduced.

This is measured-data compatibility and component verification, NOT a native
closed-loop run, independent hardware experiment or full scientific acceptance.
No commercial rights are granted by running the CLI.

```sh
PYTHONPATH=src:. python -m unittest tests.test_creator_pmsm_private -v
OEAL_CREATOR_PRIVATE_SOURCE_ROOT=/authorized/local/creator PYTHONPATH=src:. \
  python -m unittest tests.test_creator_pmsm_private -v
```

Exact-source test is optional, requires explicitly supplied local research
files, and verifies replay determinism/verify-only, held-out and rights
status, byte tamper rejection, and no publication of a failed run.
