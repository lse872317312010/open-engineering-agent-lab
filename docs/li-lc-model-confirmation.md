# Review candidate: fixed Li LC ZOH predictive ADRC model confirmation

DOI [10.3390/en18112894](https://doi.org/10.3390/en18112894).
Newly retrieved exact lawful MDPI open-access publisher PDF (CC BY 4.0),
23 pages, 7,597,228 bytes, SHA-256
e68b71e3c2a7ef31fc53218224732f0bae849f7b390110c3ebf0b4bd565bb06c.
Visually checked pages 4–6 (printed Eq4, extended state, TD and gains),
9 (Eq22–25), 12 (Eq31), 13–14 (Tables 2/3). The existing source-bound
controller is the reviewed mathematical transcription of the publisher
HTML, not a new extraction or original PDF-bound controller manifest.
The raw publisher asset is verified separately in the opt-in actual
test. Do not reinterpret existing native/ledger scope or author data
availability from that acquisition alone.

This new standalone explicit profile
li-lc-zoh-predictive-fixed-recurrence implements the current common
algorithm-confirmation/1 tuple, awaiting dispatcher review. It accepts
only the actual generated li-lc-table_zp nominal ZOH predictive
controller: 100 microsecond clock, Table2 control/observer/TD
bandwidths 500/1500/1000 Hz, Table3 Lf=2.2 mH, Cf=11 uF,
Ls=6.5 mH, Rf=.5 ohm, Rs=1 ohm, printed Eq4 coefficient branch.
Four scaled observer and three tracking states per axis (14 states),
six external inputs of current reference, sensed current and previously
applied voltage; 18 scalar equations, 40 fixed reviewed matrix parameters.
The source q-law is duplicated on d as an explicit existing assumption.
The physical Eq1–3 alternative adds Rf*Rs/(Lf*Ls) to a1; that
source conflict is preserved, not silently repaired.

## Independent confirmation

- Independent ZOH by finite augmented-matrix Taylor expansion (not the
  original SciPy expm), observer placement by Faddeev-LeVerrier characteristic
  and adjugate coefficients solved for the source repeated desired pole
  (not the original dual Ackermann implementation). Original 40 reviewed
  matrix parameter digest and exact units are additionally pinned.
- All 18 equations checked by exact rational affine coefficients, using
  the existing common helper's ten coordinate slots separately per axis:
  3 local inputs + 7 old states. Other-axis variable identifiers are
  absent from the environment, not zeroed. Even algebraically canceled
  cross-axis references fail rather than hiding nonlinear/coupled terms.
  Exact source section anchors, old-state initialization, simultaneous
  state updates and predictive command from both new state vectors are
  checked. This is exact affine arithmetic, not a Lean proof.
- 53 arbitrary independent state/input probes and 120 signed sequential
  controller-only samples, with independent matrix recurrence and current
  old/new-state, output, equation and clock comparisons.

Actual local archived model canonical hash
5168cf60eced987bc9442b1a6cdc7b692d2de7b20447aabbdf62eea3a8328ea9;
file SHA 726d5bf3f2f14d59bc3570746915edf07cae507740547ac1b62908fba68f0218.
Independent matrix maximum absolute discrepancy 1.499e-15,
observer polynomial coefficient residual 1.305e-15, ZOH final series
term max 1.533e-129. Arbitrary state A/V errors 8.882e-16 A /
1.634e-13 V; sequential 2.331e-15 A / 2.025e-13 V.
No SciPy dependency is needed by this fixed controller confirmation.

Recompiled wrong clock, assumptions, parameter/unit, state initial,
output or update mapping, old-vs-next predictive command, wrong anchor,
cross-axis input and algebraically canceled cross-axis term, wrong
source kind/citation, and modified model document fail closed.

Crucial negative evidence: actual existing wrong_sensor, pre_limit,
two_beat and stale host experiments have exactly the same recurrence
specification as table_zp apart from model ID. Rejecting these labels
does not mathematically prove the external ADC/current-sensor identity,
voltage port, hold, loading epoch or delay of the nominal runtime.
The profile confirms the fixed controller recurrence only; native plant,
physical circuit correction, physical sample/actuate clock, limiting,
stability, historical paper, original firmware/data and hardware
acceptance are not inferred. Source scope remains a printed Eq4
predictive observer/TD/SEF recurrence.

## Existing interface after review

The new module oeal.li_lc_confirmation.confirm(document, source) returns
(report, independent witnesses, columns, rows), compatible with the
existing confirm_file and EvidenceLib record_ledger_object workflow.
The report declares confirmed_scoped_recurrence and
blocked_experimental_binding_only; scientific_acceptance remains
not_evaluated. Do not generalize to all 29 LC native cases.

No shared dispatcher/CLI registration is altered in this candidate.
After explicit review, a branch for the fixed profile in
paper_confirmation.confirm_generated and the corresponding exact CLI
choice are sufficient; do not add a generic certifier or new solver.
The existing unregistered-profile test deliberately protects this
boundary until approval.

Actual tests set OEAL_LC_CONFIRMATION_ARCHIVE (the actual existing
29-case output root) and OEAL_LC_CONFIRMATION_PDF (the exact authorized
publisher source). The pure independent derivation is also exercised
without that archive. Source PDF, raw archive, and confirmation outputs
remain private and are not included in the code patch.
