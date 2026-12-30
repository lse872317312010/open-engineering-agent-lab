# Six physical workflows: diagnostic impact review

This is a **shadow report only**. The current path filters and all physical
acceptance gates remain authoritative. There are no dispatch, skip or
branch-deletion actions. The report is not a physical pass.

Run against exact Git objects:

```sh
python -m tools.physical_impact_shadow --repo . --base <full-base-sha> --head <full-head-sha>
```

With PyYAML present, the existing offline ordered path matcher provides the
reviewed workflow predicate. Without it the proposed report is FULL. Local
matching is not hosted GitHub event delivery or required-check configuration.
The versioned review manifest records the exact base, all six workflow job
commands, runner/env, 54 local static Python closure files (union), 160
resource/requirements/test/config entries (including one reviewed absence)
and exact bytes for eleven individual KIC/Zhang paper-specific paths.
Examples, FMI firmware, models and license trees are included conservatively.
The closure excludes the unrestricted general pytest root intentionally:
that test coverage is a separate obligation, not a physical-dependency claim.
Static import discovery is not a proof of runtime reachability: resource access,
lazy CLI/backend dispatch, subprocesses and dynamic imports require review.

Any other base, missing/nonancestor commit, tree-only comparison, altered pin,
unknown or mixed path, deletion/rename/mode change, resource change, workflow
change or manual request is FULL. Only exact reviewed paper bytes at the exact
reviewed base can produce REVIEWED_PAPER_ONLY; further modifications including
a dynamic import are FULL. Shared catalog/renderer changes remain unknown/FULL.
The full frozen integration can thus still receive FULL despite its isolated
paper-specific subset. Re-pinning is a separate independent review.

## Separate coverage obligations

| Workflow | Regression environment | Physical commands beyond common P6 report |
|---|---|---|
| coupling | refined | energy accounting, coupling |
| energy | refined | energy accounting |
| refined | refined | open-model references |
| p6 | p6 | coupled joint CLI, report archive |
| unified | design | open-model references, unified studies, design iteration, energy, coupling |
| thermal endurance | NumPy 2.3.5/SciPy 1.17.0 | one-hour heat-soak/cooldown |

The first five run full pytest; each retains P6 independent references,
FMI thermal, report/UI and manifests. The thermal endurance job retains
targeted Ruff and exactly the two existing thermal/energy test modules.
The refined trio has identical checked-out vendor revision, pinned requirement
inputs, Ubuntu/Python/environment, install and full regression commands.
This is a candidate for future shared regression execution **only** after
same-commit test-node identities, outcome/skip reasons, environment and external
resource identities are checked. P6 and design dependency sets differ; the
thermal job has different numerical library versions. Unittest-only ordinary
CI and conditional workbench packaging do not establish equivalent pytest
coverage, including pytest-only functions and optional dependency branches.
Retain every physical command, report, artifact, independent acceptance gate
and manual invocation. The coupling and energy tidy jobs are separate lifecycles;
unrelated paper changes are not a lifecycle decision.

Before any future dispatch change, preserve exact status/required-check semantics,
prove rich regression parity for each environment, verify resources and closure
under both trees, and exercise mixed core, unknown paths, source locks, licenses,
missing base, dynamic dependency, workflow changes, manual and mode/rename cases.
Do not rename paths or remove broad positives merely to evade builds.

The diagnostic's own paths are conventional tools/tests/docs; no workflow
files are changed. The evaluator always emits skip_authorized=false,
physical_gate_result=NOT_RUN and general_dependency_rich_test_parity=NOT_ESTABLISHED.
