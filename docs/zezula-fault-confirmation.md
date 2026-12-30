# Zezula rotating fault-current recurrence

Scope: phase-a emulation, fixed Table I fault resistances (0.456, 0.0614,
0.0200, 0.0161 ohm), sigma 0.24, ns=3, np=1, 100 us. The exact
author arXiv v1 PDF SHA-256 is pinned separately from the reviewed Eq2/3/5
transcription. The four pre-existing compiled description hashes are required.
This is a controller recurrence, not the full fault observer, physical plant,
actual voltage/angle epoch, original experiment or hardware validation.

```bash
PYTHONPATH=src:. python -m benchmarks.confirm_zezula_fault --rsc 0.0200 \
  --source-pdf /private/paper.pdf --output /private/fresh-confirmation
```

The explicit wrapper reconstructs the original specification in its original
equation order, verifies the sealed description, checks independent rational
Eq5 coefficients and exact rational bilinear monomials across the six inputs
and old state, and executes 32 signed rotating arbitrary-state cases and 160
sequential generated-model ticks. The independent scalar exponential recurrence
uses projected issued voltage, not measured terminal voltage. Both current
outputs use the old fault current; using the next state has a measurable error.
No author measurement is claimed by these probes. The prior recorded author
data comparison remains separate and unchanged. The output contains generated
model, independent-cases/trace CSVs, report and existing EvidenceLib ledger;
no author PDF or raw data is copied. Fresh output only; no shared dispatcher
or legacy benchmark change. No scientific or hardware gate promoted.
