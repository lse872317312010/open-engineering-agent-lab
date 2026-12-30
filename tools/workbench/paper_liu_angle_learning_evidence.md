# Liu 2026 angle-domain ILC private aggregate evidence

Attach the reviewed local result and receipt as `result.json` and
`receipt.json`. The loader checks exact source identity and all rendered
source-page identities from the sealed result, exact result/receipt bytes,
benchmark entry and five native/compiler source code hashes. It does not read
the raw PDF or source pages, execute experiments, or access the network.

    python -m tools.workbench.paper_liu_angle_learning_evidence --root /local/evidence --out /local/new.html

Private workbench fragment API:
`render_local_liu_angle_learning(load_liu_angle_learning_projection(local_root))`
from `tools.workbench.paper_liu_angle_learning_evidence`.

The panel displays numerical source display intervals, not source images or
waveform reconstructions. It highlights electrical rather than mechanical
order, the FFT axis unit conflict, the 50 rpm second harmonic bar/table
discrepancy, THD increase, and explicitly labels uncertain comparisons.
The conditional native PI sensitivity is not author NTSMC/ESO/ILC or hardware
validation. All twelve native cases and 96 gain-unit/filter-placement
alternatives retained; no promotion of scientific acceptance. Python standard
library only; source identity or changed code fails closed.
