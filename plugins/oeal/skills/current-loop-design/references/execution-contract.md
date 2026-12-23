# Execution contract

Use this skill with an OEAL checkout containing the existing `oeal` CLI,
`create_experiment_tools`, and `benchmarks/validate_p3.py`. The initial package was
checked against `6709e916ba91ad9fc2a3cecf027d9e4dd398584d`; record the actual
checkout used. Python >= 3.10 and the dependencies declared by that checkout's
`pyproject.toml` are required. No hosted LLM credential is needed for the benchmark.

## Fixed B1 starter

Source: `examples/ir/foc-experiment.json`, `src/oeal/metrics.py`, and
`src/oeal/agent_tools.py`. Read those files for the authoritative values.

| Property | Starter value or rule |
|---|---|
| Goal | id = 0 A; iq step = 5 A at 1 ms |
| Plant | Synthetic PMSM; SI parameters in the JSON; not a measured motor |
| Timing | 20 ms run; 50 us control; 5 us integration step |
| Supply | 48 V bus; averaged voltage actuation; no switching waveform validation |
| Tunable fields | `bandwidth_per_s`, `tracking_rate_per_s`; finite numeric values in (0, 5000] |
| Acceptance | Steady error <= 0.05 A; overshoot <= 0.5 A; settling <= 5 ms; zero voltage violations |
| Evidence | `model_simulated`; raw results are bound to the session that produced them |

Bandwidth settings have units of 1/s; do not label their numeric values as Hz.
Keep fractional transport delay, computation delay, sample frequency, and closed-loop
bandwidth distinct. The starter does not demonstrate a hardware timing guarantee,
stability proof, saturated FSCD controller, or independent plant validation.

## Fresh evidence for the starter

The named-run commands require a Git checkout implementing both `--run-id` and
`--verify-run`. The caller supplies a fresh UUID in hex form and checks both
process exits. The second process uses the checkout revision and frozen input
to reconstruct both raw results, both verdicts and the iteration in a new
protected session. No files are created by replay. Missing or altered evidence
must stay visible. Never accept `outputs/p3/report.json` for a named run.

The deterministic hash covers the iteration, so different runs at the same
revision can have identical repeat hashes. Compare the caller's ID as well.
Exact replay needs the same runtime and source. Record the Git dirty state.
A matching receipt is a consistency check, not a signature.

## Existing API example

Run this from the OEAL checkout with its Python environment. Keep the session alive
through verification; a new process cannot authenticate an old session's trace.

```python
import json
from pathlib import Path
from oeal.agent_tools import create_experiment_tools

goal = json.loads(Path("examples/ir/foc-experiment.json").read_text())
session = create_experiment_tools(goal, Path("outputs/current-loop/ledger"))
candidate = session.propose_change({
    "bandwidth_per_s": 2000.0,
    "tracking_rate_per_s": 2000.0,
})
raw = session.run_experiment(candidate)
verification = session.verify_change(candidate, raw)
print(json.dumps(verification, indent=2, allow_nan=False))
```

The verification recomputes metrics from the raw trace; do not use self-reported
`result["metrics"]` as the decision. For IR 0.2 studies the same factory delegates
to `StudyTools`, with profile-specific bounds and assets. Read
`src/oeal/study_tools.py` and the selected study before using that path. The native
B1 demonstration does not establish equivalence to those profiles.

## Missing capability and evidence

- Missing Python package: install the declared project dependencies in the selected
  environment; do not substitute a new solver.
- Unsupported model/backend/target: report the exact mismatch. Do not change the
  protected goal or silently claim a generic fallback is equivalent.
- Failed fixed acceptance: retain raw outputs and propose a bounded gain change;
  separate a numerical error from a physically infeasible requirement.
- Missing MATLAB/Simulink: the native B1 path can run independently. A requested
  MATLAB experiment remains unverified unless an authorized runtime actually runs it.
- Changed source/acceptance or missing trace provenance: record the change and
  rerun the affected verification; a hash alone is not a signature or proof of origin.
