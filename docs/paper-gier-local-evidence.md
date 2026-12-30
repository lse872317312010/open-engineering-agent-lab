# Gier Eq13 historical evidence projection (operator-local)

DOI 10.3390/en17236096, exact published source and four-quadrant data were
audited previously. The fixed24 ledger already records historical archive
SHA-256 1938f1a682b491fe85b8de38aea9f9c2abe7fbe53e3e2ecb6569f1dc5e2a28c3.
The catalog documents the separate source-pinned replay command
benchmarks.gier_eq13_resistance (requires original authorized source PDF
and official supplement ZIP, optional openpyxl).

For a **private existing-result view**, the operator instead supplies the
exact previously retained OEAL-Gier-Eq13-resistance-chain-0159.zip
(450,498 bytes). This adjunct verifies that fixed archive fingerprint,
exact selected historical result/derived-error file SHA and size,
canonical catalog entry, fixed24 ledger and current source/transcription
pins. It never extracts or executes archived code or reads the raw PDF
and workbook, never regenerates a model or runs a simulator. No raw
rows or source text are embedded in the HTML returned. All aggregate
statistics are recomputed independently from the 2084 derived rows
(521 per quadrant), using only Python standard library, including six
error modes, per-quadrant grouping, flux difference RMS, drift sign
count, error/torque-delta identity and symmetric before/after effects.
Archive byte identity is not a new original-source replay.

**Result.** Two-sided resistance averaging improves 1424 rows versus
before-only and worsens 660. Those improvements remove 1871.381 Nm²
of squared error while worsened rows add 2034.746 Nm², net 163.364 Nm².
This explains why RMS increases 1.524571 to 1.550067 Nm despite the
maximum absolute error decreasing 7.003354 to 4.866364 Nm.
Q1/Q4 RMS worsens; Q2/Q3 improve. Ten post-minus-pre resistance
differences are nonpositive, not negative resistances. Historical
retrospective full-row mean is a lookahead comparison, not a predictor.
No dynamic time-series or direct flux truth, source hardware or online
predictor acceptance is asserted.

This module is a projection adjunct, not a new viewer. Its narrow
integration into the existing private paper workbench is:

```python
from tools.workbench.paper_gier_evidence import (
    DOI, load_gier_projection, render_gier_panel,
)
# canonical_catalog_row is the validated existing row for DOI.
projection = load_gier_projection(authorized_archive_path, canonical_catalog_row)
panel = render_gier_panel(projection)
# Insert panel only into the Gier fixed24 article/supplement.
```

Existing renderer hook: optional `--gier-evidence-archive`
(operator-local path, no extra digest argument since the source ledger
pins this exact historical archive). Only load when specifically
requested, and only when the canonical selected catalog contains DOI
10.3390/en17236096. The returned HTML fragment appears only in that DOI's
embedded or standalone row; existing catalog gate/availability labels
remain unchanged. No archive content included in static public builds.

Test without optional site packages:
```sh
PYTHONPATH=src:. OEAL_GIER_EQ13_ARCHIVE=/authorized/exact-archive.zip \
 python -S -m unittest discover -s tests -p test_paper_gier_evidence.py -v
```
