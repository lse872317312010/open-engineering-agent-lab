# BAM eRob low-speed reversal: operator-local measured event replay

Existing DOI 10.1109/ICRA55743.2025.11128640, exact author arXiv v1
manuscript (not conference VOR), SHA256
`2f40bd7cf580d13b9e76b940d0133cd5632dc17287cddc22f47ae1e22b1de0ff`.
Previously reviewed source repository at commit
`64d256bcc513f7883eb467ed7added33d4bfee16`. Current repository license
Apache-2.0 at previously verified later commit; parameter blobs identical.
The exact source-data archive SHA256
`c5be5559f16a92a47909b0f00ce36eccb7be50c4ae3bf639a7bfd6e7ebf4264b`
contains 60 logs ×6001 already-author-interpolated measured samples at 1ms.
Separate dataset rights not confirmed: operator-local private research only.
No author scripts executed, raw rows, source params, traces or file identities
disclosed.

```sh
PYTHONPATH=src:. python -m benchmarks.bam_erob_reversal_local --source-root /absolute/authorized/source --out /absolute/local/new.json
OEAL_BAM_REVERSAL_SOURCE=/absolute/authorized/source PYTHONPATH=src:. python -m unittest discover -s tests -p test_bam_erob_reversal_local.py
```

Distinct from prior 6-second full rollouts and independent M1 measured
momentum fit (excluded near-zero and reversal windows). Preserve prior
39 train / 21 holdout log membership (mass19.6kg or kp100, not balanced).
Use all60 logs for aggregate event metadata only. Threshold signs are
±1 at |measured v|≥0.1 rad/s, otherwise 0. Find consecutive threshold
runs of ≥10 samples. Consecutive qualifying opposite sign runs separated
by no more than 100 samples define a reversal candidate. Window starts
50 samples before old run's exclusive endpoint, ends 50 samples after
new opposite run start (inclusive). Require old direction throughout
the initial 50 samples, all enable true, and no overlap (including
shared endpoint) with earlier accepted window in same log. Exact first
qualifying opposite run checked inside window. No admission if ambiguous.
Actual 180 events across 25 logs, 19 disabled exclusions across all60;
heldout 66 events across 8 logs, 5 disabled exclusions, 19 long gaps,
32 same-sign stable-neighbor pairs. Held events: 1 mass-only, 63 gain-only,
2 both. Train events never simulated in this follow-up.

Predeclared matched controls use the same log, duration, initial direction,
entire speed-stable old sign, enable, disjoint from every event and other
control, initial speed tolerance max(0.1rad/s, 20% of event anchor magnitude).
Chronological greedy match by least initial speed gap, then nearest time,
then earliest. Actual 49 controls, 17 unmatched events; no relaxed gate.
False opposite stable-event count is conditional on this matched subset,
not a generic specificity metric.

Use frozen author M1 and M6 parameter files, no new fit or selection.
Reset only actual initial q, v; replay subsequent measured feedback
current from the author-interpolated source at nominal logged k via ZOH.
Not a future-deployable forecast (uses subsequent recorded input). Actual
acquisition clock/voltage/resistance/torque unavailable. Retain source code
48V and 2Ω default torque-voltage limit and new-velocity position update.
Reuse existing source friction_budget and compiled kinematics. Independently
compute scalar friction budget, clamp stopping torque, speed and equivalent
position update; compare separate units and eight-tick/final compiler probes.
Positive instantaneous friction×old velocity and free-step speed constraints
are separate numerical observations, not continuous passivity proof.

Three M6 negatives: wrong demand-as-current port, zero friction, literal
quadratic omitting source code sign gate. All five branches same 66 events
and 49 controls. Opposite threshold stable ≥10 consecutive samples,
crossing at first qualifying sample on nominal 1ms grid. Missing crossings
and terminal old direction/unsettled retained. Delay MAE conditional on hit,
and explicit paired common-hit comparison; ±10ms is this audit's engineering
criterion, not original author acceptance. Local angle/speed MAE excludes
exact initial reset sample, equal-window and sample-weighted reported.
No author model retraining, original fit-set membership, controller
optimization or actual torque measurement is inferred.

Initial actual results: M1 measured 61/66 opposite events, 27 timely,
15.115ms hit-only timing MAE and .192625rad/s equal-window speed MAE.
M6 measured 65/66, 33 timely, 14.677ms, .152717rad/s.
Wrong demand-as-current 65/66, 35 timely, 14.277ms, .147534rad/s
(improves this conditional metric despite wrong port; not validation).
Literal quadratic 65/66, 34 timely, 14.769ms, .152356rad/s.
Zero friction 60/66, 11 timely, 22.233ms, .292254rad/s.
0/49 false opposite events per branch, no broader deployment claim.
All branches completed, no source velocity bound hit. The five M1 and one
M6 measured missing events end unsettled, not stable old direction.
No original paper/full scientific or hardware acceptance.
