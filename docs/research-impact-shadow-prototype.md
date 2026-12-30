# Research-impact classifier: shadow prototype only

This tool observes a hypothetical impact decision. It **never authorizes
skipping a job**, modifies workflow definitions, changes branch protection,
or claims physical acceptance. Existing workflow filters and all manual,
scientific, hardware, native and release gates remain authoritative.

## Replay

From the OEAL checkout containing this prototype:

    python tools/research_impact_shadow.py --repo /path/to/checkout \
      --base <40-or-64-hex-commit> --head <40-or-64-hex-commit>
    python -m unittest discover -s tests -p 'test_research_impact_shadow.py' -v

Tree objects are accepted for read-only diff evidence but always return FULL:
an uncommitted tree cannot establish commit ancestry. The exact raw Git diff
contains status, modes, blob IDs and NUL-separated paths with renames disabled.
The result records base/head tree IDs, raw-diff SHA256, policy SHA256 (including
evaluator and stdlib-name hashes), each path and all reasons. Unknown or
ambiguous compare, manual replay, empty diff, unreviewed path, deletion, rename,
type or mode change, or parse/analysis uncertainty produce FULL. An unknown
path takes precedence; the expensive dependency scan is then unnecessary.
An isolated candidate is merely a positive shadow signal, not a skipped job.

Exact positive roles are the three reviewed standalone profiles (Zhang,
Li LC, Zezula), their named wrappers and named tests/docs. No directory
wildcards and no paper catalog exemption. He and other profiles need
independent review. For an isolated diff, both tracked trees are parsed using
AST; absolute/relative/function-local imports, package initializers,
aliases, transitive references and from-package import submodule cases are
conservatively included. Every nonallowlisted Python file is a potential
physical entrypoint; same-name module ambiguity adds all candidate edges.
Unreviewed external imports, dynamic/resource/import symbols such as
import_module, open, exec and reflection generate FULL. No source
code or author code is executed by the classifier. Output includes a
dependency-graph hash and detected hazards/reverse reachability.

**Limit:** this is deliberately not a sound static Python analyzer. Reflection,
computed attribute names, native code, packaging, environment/entrypoints,
asset/resource lookups, untracked files and external behavior can exceed AST
knowledge. The broad hazard rule will conservatively overreport on existing
real trees. No previously identified dynamic hazard is pre-approved.
The synthetic positive witness only proves basic classifier behavior,
not that real repository profiles are eligible to skip. Future approved
dependency declarations must be immutable, reviewed exact identities with
independent entrypoint/resource closure and adversarial tests before allowing
any skip. A changed classifier, policy, workflow, requirement, lockfile,
catalog or shared source remains FULL.

## Observed existing trigger differences

Exact audit of prior 5887a9d -> 50982eb frozen candidate (77 changed paths):
all 13 broad physical workflows match three added src profiles. Hypothetically
subtracting only those profiles would remove seven matches (cyclic-mismatch,
fmi-host, fmi-servo, joint-robustness, p1-evidence, p5-cross-compile,
processor-emulation), but six remain from Katz thermal benchmark/test paths
(coupling-evidence, energy-evidence, p6-evidence, refined-models,
thermal-endurance, unified-design). Unified-design additionally matches
paper_study paths; MSL identification separately matches Gao identification
on push. General CI also contains internal native-view/Track E/F source
filters, which are unchanged.

Exact next candidate c52e611 -> ba0928 (70 changed paths) is different:
existing path glob matching finds general CI (44 paths) and workbench-assets
(11 on push, subject to its existing job-level marker/manual condition),
but no broad physical workflow match. The classifier returns FULL because
it is a tree snapshot and all changed paths are outside its narrow reviewed
allowlist. That result does not itself request a physical job or override
the actual workflow. These comparisons were read-only local evaluation of
the checked-in path patterns, not a hosted Actions execution.

## Future dispatch migration guard

Do not apply path exemptions or rename files. First compare this observer
against actual full hosted workflow results in a shadow rollout. Known
physical workflows also run unrestricted pytest/ruff with dependencies such
as SciPy, MuJoCo, motulator, FMPy; lightweight general CI unittest alone is
not an equivalent replacement. Preserve per-environment test identities,
expected skips, source fixtures, independent physical and report checks.
Only after a separate reviewed policy and parity evidence could a cheap
mandatory contract job decide explicit per-group FULL/NOT_APPLICABLE.
Missing/unknown never means success, and NOT_APPLICABLE never means
a current physical replay PASS. Manual and complete release validation
remain FULL. Required checks and branch protection must be evaluated
before changes: path-filtered workflows can stay Pending.

GitHub reference:
https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
