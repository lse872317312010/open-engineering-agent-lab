# Operator-local Sun archived conditional native evidence

Sun DOI 10.1109/TIE.2025.3552258 is one of the fixed24 papers. The existing
reviewed conditional-native benchmark pins an exact historical archive,
all 15 trace files, summary and original serialization-failure receipt.
A previously authorized local copy of that archive can be projected:

```sh
python -m tools.workbench.paper_experiments --catalog catalog.json \
  --output /private/new.html --include-historical \
  --sun-native-archive /private/OEAL-Sun-native-conditional-current-loop.zip \
  --sun-native-case 400-ab_positive
```

The archive SHA is already pinned by the reviewed benchmark, not by a
user-editable receipt. Both options are required. The tool reads the sealed
ZIP in memory without extracting or executing it, checks every manifest
entry, all case trace digests, summary and initial-failure receipt, exact
catalog source-math entrypoint and native dependency code pins. It checks
all 15 cases and 983 periods, epochs, one-period voltage/current handoff,
reference step, stop guard and recorded vector RMS definitions. It does
not load the original PDF or candidate model files; only their previously
recorded identities are displayed. It does not verify a new execution,
construct a model graph or re-evaluate paper/hardware acceptance.

Six cases complete; nine stop after the hypothesized 15 A envelope crossing.
The plot uses recorded sampled q-current and reference, with a separate
interval endpoint, and the reported RMS is start-of-tick dq vector RMS,
not q-only. Incomplete post-step/terminal windows remain absent. The
original LPF, VSI nonlinear compensation, physical PWM and full speed-loop
conditions are unconfirmed, and original publisher geometry discrepancies
remain unresolved. The exact archived failed-run receipt is preserved.
No raw ZIP/source/CSV bytes, private path, active code, new solver or
evidence store appears in the report. The optional panel attaches exactly
once to the canonical fixed24 paper article, retaining its original gates
and standalone supplemental catalog entry. Default public output is unchanged.
