# Zhang Eq10 → StudyTools/B1 admission preflight

Audit exact repository main 7607ade6 and the source-ready Zhang flywheel
benchmark DOI 10.3390/en13061458. Reuse its existing authenticated
receipt/source-transcription/generated-model and all actual native trace
checks. This preflight is not another solver, controller or official
registered experiment.

```sh
PYTHONPATH=src:. python -m benchmarks.zhang_study_preflight \
 --evidence /private/existing-zhang-output \
 --receipt-sha256 PREVIOUSLY_TRUSTED_SHA256 \
 --case 12000-500-1.0-oracle
```

Other deliberately bounded cases are `12000-1000-1.0-oracle` (clipped)
and `12000-500-1.0-no_delay` (wrong timing). Actual sample currents are
placed in existing StudyTools SI streams (solver_samples); the last recorded
next-state current supplies a separate endpoint-inclusive current stream.
No absent voltage, duty, mechanical state or controller output fields
are filled with zeros, and no SimulationResult or B1 score is manufactured.

## Existing incompatibility, observed against actual code

1. `StudyTools.propose_change` permits allowlisted gains only; arbitrary
   controller model hash rejected. IR 0.2 schema rejects the proposed
   unregistered profile `native_generated_fixed_speed_v1`.
2. On source-clock diagnostic clone of the existing host goal (not a new
   protected experiment), `studies.recompute` rejects 1000 samples missing
   the endpoint. After using the actual recorded endpoint at 0.2 s, it
   rejects the 3-column current stream because native_foc_v1 requires its
   exact 13-column FOC stream. Legacy B1 current_step_metrics rejects it too.
3. Actual nominal source fixture initial hold is 114.05324395 V, loaded
   epoch -1; native FOC delayed validation instead requires initial equal
   0.5 duties (zero differential voltage). No guessed duty data is supplied
   to that guard. The source case uses fixed imposed mechanical speed
   and a source reference schedule of five levels at 0/20/70/120/170 ms.
   Holding the first -6 A step as B1 would mislabel 400/1000 intervals.
4. Actual raw command includes conditional exact EMF-cancellation fixture
   voltage, not bare Eq10 output or author ESO; no true raw duty, physical
   mechanical angle/speed or full endpoint control row is directly recorded.
   The high-gain four-clip and wrong no-delay branches are kept as negative
   source witnesses, never compared as formal B1 acceptance.

## Minimum thin host interface for future review

The existing native FOC solver is not pluggable: `simulate_foc` constructs
its own PI state and `studies.REGISTRY` dispatches only reviewed fixed
profiles. Do not turn a source string, generated document or Agent callback
into a generic executable. The following is a proposed versioned,
allowlisted single-profile extension, **not implemented or registered**:

- **IR schema and registry:** a distinct `native_generated_fixed_speed_v1`
  ModelSpec/ExperimentSpec capability. Protected typed fields identify the
  exact source and source-bound generated artifact/confirmation digest,
  reviewed adapter id (e.g. zhang-eq10-oracle-v1), fixed electrical speed,
  source parameter set, phase convention, sample/substep clock, explicit
  nonzero initial stationary voltage word, current reference schedule,
  current/voltage domain, numerical budget and independent evidence policy.
  No arbitrary code/callback/solver path. Reuse exact source/compiler
  identity verification before running; require a separate approved
  source-specific confirmation profile, not inherited generic recurrence pass.
- **Native adapter:** a fixed reviewed host dispatcher in existing study
  execution; use the existing source-bound generated controller and native
  electrical hold/independent reference from Zhang witness. Keep fixed-speed
  electrical projection separate from dynamic PMSM mechanical host.
  Expose input i_d/i_q/r_d/r_q and old/new state, bare compiled u_d/u_q,
  conditional feedforward, issued dq/issue angle, loaded epoch, applied
  stationary voltage/duties with explicit derivation provenance, clip flag,
  actual native currents and interval-end state. One computation per
  verified tick; independent reference shares the exact clock and plant.
  Require an actual endpoint event (no new command). Source-bound adapter
  should refuse missing source/port/clock/limit fields and unresolved
  original ESO rather than guessing.
- **Results, metrics and protected study:** extend the native registered
  profile validation and `recompute` dispatch plus schema signal contract
  rather than claiming native_foc_v1 columns or changing its zero-hold
  invariant. Preserve B1 single-step metric unchanged. A new scheduled
  reference metric consumes exact full reference/actual clocks, reports
  per-transition/current tracking, clip/voltage domain and independent
  residuals separately. Register only reviewed tunables in StudyTools;
  compare against PI on same source plant, fixed speed, reference schedule,
  initial hold and voltage policy, without silently claiming matched
  bandwidth. New acceptance thresholds require separate review; no current
  value is promoted. Persist a genuine integrated result via existing
  hash/stream/EvidenceLib, then draw its existing model/experiment view.

The practical next patch must review shared registry/schema, native host
dispatch, protected scope, result validation and recompute together. This
standalone code changes none of them, and demonstrates exact real blockers
ahead of that migration. Scientific, hardware and B1 acceptance remain
not evaluated.
