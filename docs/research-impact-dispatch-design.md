# Draft: fail-closed research impact dispatch

Status: design only; no workflow, branch-protection, or scientific-gate change.
Current path filters remain authoritative. The 106-paper combined batch
has 14 required physical campaigns under existing policy. Do not rename
research paths or exempt them by naming convention.

A future lightweight impact-contract job could run on every main push and
pull request, while manual full validation remains available and FULL by
default. It would compute exact base/current Git-tree differences with
`--name-status -z --no-renames`. Missing/ambiguous base, nonancestor/rebase,
parse errors, deletion/rename/mode changes, unknown files, shared runtime,
configuration, workflow, requirement, lockfile, or contract changes must
fall back to FULL. A reviewed positive allowlist would name exact isolated
research modules, wrappers, tests/docs and catalog records, not directories
or wildcards.

The contract must independently verify physical entrypoint dependency
closures in both trees. AST analysis must resolve absolute and relative
imports, local imports, package initializers, alias/re-export mappings,
and transitive dependencies. A standalone module may import the core;
physical/core reachability of that module is disallowed. Dynamic imports,
reflection, subprocess, resource or file access that cannot be soundly
resolved require a reviewed pinned declaration or FULL. Record exact diff,
policy and closure hashes, reasons per job and a mandatory explicit status.
Do not describe NOT_APPLICABLE as a current physical replay PASS.

Before using a skip decision, run the classifier in shadow mode alongside
existing validation and compare job/test identities. Current general CI is
not necessarily dependency-equivalent to physical workflows' unrestricted
pytest (SciPy, MuJoCo, motulator, FMPy, etc.). Preserve their test identities,
expected skip reasons and dependency-rich coverage before relocating any
heavy execution. The manual and original scientific/hardware gates remain
unchanged. Follow branch-protection requirements: a path-filtered required
workflow can remain pending; an always-run aggregate with explicit FULL or
NOT_APPLICABLE is preferable to assuming a skipped workflow passes.

The current standalone Zhang/LC/Zezula profiles are only imported by
specific wrappers and tests, but the full combined batch also matches
Katz thermal paths, a typed paper-study adapter and Gao identification.
Thus excluding just standalone profile modules would not make this batch
skip-safe. A future He profile needs separate reviewed reachability audit.
Do not broaden an allowlist without evidence. No implementation starts
until shadow-mode design and test parity can be evaluated reproducibly.

GitHub workflow path/filter documentation:
https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax

Required checks troubleshooting:
https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks
