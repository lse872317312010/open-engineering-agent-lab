# Review candidate: explicit Zhang Eq10 model confirmation

This is an isolated profile implementation suitable for the existing
algorithm-confirmation/1 interface, pending review of registration.
It does not change the common confirm_generated dispatcher, CLI choices,
native study registry, solver, catalog or historical gate. No generic
certifier/callback, runtime parameter search, or duplicate native replay
is added.

Profile ID: zhang-flywheel-eq10-fixed-recurrence.
DOI [10.3390/en13061458](https://doi.org/10.3390/en13061458).
One nominal feedback-only operating point from the reviewed source:
12000 rpm, 1 pole pair, 200 microsecond sample clock, R=.17 ohm,
L=Lhat=.00352 H, gain K=500*pi*L. The exact bundled mathematical
transcription is pinned (source and source-manifest identity, including
direct DOI citation), and the actual source-archived generated model is
the identity under test. The common profile itself confirms the reviewed
transcription, not a re-read original PDF. The optional actual source
fixture test separately rechecks the authorized exact publisher PDF with
the existing source-bundle loader.

Four anchored scalar equations are independently reviewed in page 4 Eq10:
two error components (A) and two feedback commands (V), old voltage states
in V and old current-error states in A. The fixed recorded gain components
(all V/A) are checked against independent simplified trigonometric source
formula g=K*(cos(2theta)+j*sin(2theta)),
h=-K*exp(-R*T/L)*(cos(theta)+j*sin(theta)) at theta=omega*T. This is
independent of the original complex product implementation. The exact
stored decimal coefficients, not a fit, are used in the existing rational
affine coefficient expansion, with every coefficient for four equation
rows and eight ordered input/old-state coordinates checked. Floating
transcendental arithmetic is not an exact Lean proof. Old state is not
mutated; all four declared state updates are committed simultaneously.

Independent reference checks use 29 arbitrary old-state/input vectors
and 120 deterministic signed sequential inputs, checking equations,
outputs, old/new state and clock. Actual source archive result:
gain derivation max difference 2.220446e-16 V/A; arbitrary-state max
errors 0 A / 1.776357e-15 V; sequential 0 A / 2.131628e-14 V.

The nominal archive generated document byte SHA is
855e6bf76e08711a3a8cfd37b18f47c975a9bc76990e2ce87b7135965c4ab36a;
canonical generated model hash is
283dcaa21e55000fa631ac6cbe745aa4a155bd7ea4dc818d5effae0c5de3e209.
Other speeds, high gain, inductance mismatch, different source citation
or kind, recompiled timing/state/port/sign/assumption/gain mutations
and a modified generated document fail closed.

## Deliberate limit

The source profile's fixed-speed/issue-angle/full-sample-delay assumptions
are checked as declared model scope, not proven physical scheduler
behavior by this controller-only verifier. The actual source archive's
no-delay runtime witness has **byte-identical generated feedback controller**
to the reviewed nominal case, so this profile cannot tell the two runtime
timings apart. Physical hold, estimator ESO, fixture feedforward, voltage
limiting, plant/clock, closed-loop stability, original author experiment
and hardware remain separate gates. No generated model is admitted to
native FOC merely by this confirmation. Other operating points need
separate reviewed source-bound profiles. Existing native archive
verification retains the high-gain clipped and wrong-timing negative cases.

The report uses model_confirmation=confirmed_scoped_recurrence,
closed_loop_admission=blocked_experimental_binding_only,
scientific_acceptance=not_evaluated. It returns the same tuple
(report, independent witnesses, sequential columns, sequential rows)
as Fang/Hinkkanen, so existing confirm_file/record_ledger_object can
publish it without a second receipt framework.

## Explicit versioned entrypoint

The prior common dispatcher and CLI are byte-pinned by Fang and Hinkkanen
receipts. They remain unchanged. The standalone typed wrapper requires the
actual local source PDF bundle and verifies the fixed feedback model with
this profile before writing fresh operator-local confirmation, witness,
trace and ledger files using existing EvidenceLib primitives.

```sh
PYTHONPATH=src:. python -m benchmarks.confirm_zhang_feedback \
  /authorized/12000-500-1.0-oracle.generated.json \
  --source-root /authorized/zhang-source --output /private/fresh-confirmation
```

The wrapper checks the exact PDF identity using the existing source-bound
loader. The recurrence verifier still checks the reviewed transcription;
it does not derive a controller from arbitrary PDF text. New wrapper
receipts identify both components without rewriting earlier receipts.
This is a confirmation-only entry, not an admission to a closed-loop study.

Actual tests set OEAL_ZHANG_CONFIRMATION_SOURCE_ROOT and
OEAL_ZHANG_CONFIRMATION_ARCHIVE to authorized exact local sources/previous
actual generated artifacts. The profile's typed positive/negative unit
tests also run from the bundled reviewed transcription. The common
legacy dispatcher deliberately stays unmodified.
