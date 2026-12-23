---
name: current-loop-design
description: 复现电流环整定并独立验证，保留失败方案和原始波形。 Reproduce and evaluate PMSM current-loop tuning in Open Engineering Agent Lab (OEAL) using its existing CLI, protected experiment sessions, raw traces, and fixed acceptance. Use for FOC/PI current-loop design, settling or overshoot diagnosis, gain proposals, and repeatable motor-control evidence. Requires an OEAL source checkout and Python runtime; supports offline model simulation, not device control.
---

# Current-loop design

## Establish the task and runtime

1. Locate the OEAL source checkout in the workspace. Read its `CONSTITUTION.md`,
   `AGENT_GUIDE.md`, and the experiment's model/clock contract. The plugin cache is
   a distribution of instructions; it is not an installed OEAL Python runtime.
2. Record the user's current target, constraints, and requested backend. For an
   unchanged starter task use `examples/ir/foc-experiment.json`. Read
   [the execution contract](references/execution-contract.md) before tuning.
3. Work from the checkout root. Record `git rev-parse HEAD` and
   `git status --short`. Use an existing project environment or create a local
   virtual environment and install the checkout with `python -m pip install -e .`.
   Check `python -c "import oeal; print(oeal.__file__)"` to avoid using another copy.
4. Use `oeal validate-spec examples/ir/foc-experiment.json` and `oeal list-models`
   for schema and declared capabilities. A catalog entry is not a runtime or
   license availability check. Follow an explicit backend request; never convert
   a MATLAB request to the native example without disclosing the changed scope.

## Reproduce the fixed starter task

Use the caller's fresh run ID (32 lowercase hex digits) if supplied. Otherwise
generate it once as below. From the checkout root use the selected Python
environment for both commands. On an older checkout without these flags, report
that fresh-run verification is unavailable. Never downgrade silently.

```bash
run_id=$(python -c 'import uuid; print(uuid.uuid4().hex)')  # omit for a supplied ID
python benchmarks/validate_p3.py --run-id "$run_id" &&
python benchmarks/validate_p3.py --verify-run "$run_id"
```

Require both exits to be zero. Match the run ID, commit and repeat SHA-256 in
`p3.json` and `p3.verified`. Inspect only `outputs/p3/runs/<run_id>/report.json`
and its adjacent `ledger/`. Keep the failed probe, successful repair and raw traces.
Report both verdicts and the four B1 metrics with units. The fixed proposals run
twice. A separate read-only replay checks all five ledger objects. This is an
offline model regression. It does not measure model selection or agent efficiency.

On a nonzero exit, missing receipt, read-only output, reused ID, timeout or
mismatch, stop and report the command, run ID, error and missing evidence.
Never cite an older success, change permissions, switch directories or retry
with another ID to obscure the failure. A previous report can still exist.

For one explicit CLI simulation, use:

```bash
oeal run-experiment examples/ir/foc-experiment.json --output outputs/current-loop/result.json
```

Treat this exit code as execution status. It is not an acceptance verdict. For
candidate acceptance use `verify_change` in the same protected session, as below.

## Evaluate a proposed tuning change

Use `oeal.agent_tools.create_experiment_tools(goal, ledger_dir, assets_root=None)`
and its existing sequence:

1. Construct the session from the approved goal before proposing changes.
2. Submit only allowed gains to `propose_change`.
3. Pass its candidate unchanged to `run_experiment`.
4. Pass that candidate and its raw result to `verify_change` in the same session.
5. Compare verified results with `compare_results`; retain each proposal, raw
   result, verification, hypothesis, and failure in the existing ledger.

Use the reference's short API example. Do not duplicate the solver, acceptance
metrics, gain bounds, backend registry, or evidence writer inside the plugin.
Never tune the target, budget, model, thresholds, samples, or result metadata to
make a failed proposal pass. The API protects a session's input and raw trace;
it is not an operating-system security boundary against code changes.

## Report and handle failures

Report the task/goal hash, source commit and dirty state, backend and dependency
versions, units, clocks and model assumptions, exact commands, both failed and
passed metrics, output paths/hashes, and remaining uncertainty. Use
`model_simulated` for this workflow. State when runtime, MATLAB/toolboxes, external
assets, or a requested model are unavailable; preserve the error and choose a
different capability only after checking the task contract. Do not repeatedly
retry deterministic validation failures.

For a different target or plant, explicitly define a new experiment and frozen
acceptance before tuning. Do not present the 5 A starter as validation of a user's
physical motor. For fractional-delay or Lean work, inspect the actual checked-out
feature and its evidence first; an open research PR is not a capability on `main`.
