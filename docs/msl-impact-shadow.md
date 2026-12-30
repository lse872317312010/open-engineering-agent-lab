# MSL identification impact: diagnostic only

The existing MSL workflow runs full pinned scientific dependencies, repository-wide
Ruff and pytest, then the expensive parametric FMU export, separate experiments,
fit/freeze, unused-case prediction, independent reference and report/UI gates.
Its current benchmark wildcard also matches the unrelated Gaz Panda author-data
runner, including on main push with the separate housekeeping job.

This standalone diagnostic records **what the reviewed path policy would match**, not
what GitHub actually ran. It has no workflow integration, permission to skip,
approval token or successful physical gate. Full physical/manual gates are unchanged.
No CI action, branch deletion, author-code execution or raw data is included.

```sh
python -m tools.msl_impact_shadow --repo . --base <full-base-commit> --head <full-head-commit>
```

The manifest freezes the 18-file locally reviewed Python closure of the five
physical entrypoints and 16 additional resource/test/config paths, including
workflow, Modelica/export script, requirements, source-lock contract, report
and licenses. This list is evidence of the reviewed local static closure, **not**
an exhaustive dependency or dynamic-resource graph. The reviewed workflow pins
Docker/compiler and MSL source versions through the builders. Any changed resource,
unknown path, mixed bundle, nonregular change, missing/nonancestor commit or changed
pin is FULL. The positive counterfactual is restricted to the exact reviewed Gaz
file bytes, not an arbitrary file of that name; changed source, including dynamic
import edits, is FULL. Known Gaz source reads are part of those exact reviewed bytes.
Tree-only comparisons are diagnostic FULL; they do not establish commit ancestry.

| Fixture | Existing local predicate | Proposed shadow |
| --- | --- | --- |
| Exact reviewed Gaz-only addition | trigger incl. main tidy | REVIEWED_GAZ_ONLY |
| Gaz + fit, thermal core, workflow | trigger | FULL |
| Modelica/export/contract/requirements-only | no trigger | FULL |
| Builder or adapter only | no trigger | FULL |
| Any unrelated or unknown path | depends on current patterns | FULL |
| Changed Gaz bytes, delete, symlink, mode change | depends on current patterns | FULL |
| Manual dispatch | trigger | FULL |

The original wildcard must not simply be negated: doing so leaves the currently
missing resource-only triggers unchanged. A separately reviewed future design
would keep a cheap always-run exact-range gate for the existing branches and
manual FULL, require equivalent dependency-rich full regression coverage on
every applicable change, and preserve the same fit/held-out and acceptance
artifacts. A tidy lifecycle decision belongs separately to the MSL branch
lifecycle rather than unrelated Gaz edits. Shadow reports, test scenario
outcomes and static import review do **not** establish that parity or authorize
the transition. The retained synthetic evidence remains model-simulated, not
independent physical hardware calibration.

Local simulation is not hosted GitHub dispatch evidence (server diff limits,
event types, cancellations and scheduling can differ). No physical validation
is run by this tool. Re-pin only after independent dependency/resource review;
do not broaden the exception based on a path naming convention.
