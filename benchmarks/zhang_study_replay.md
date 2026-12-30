# Zhang Eq10 protected scheduled-current replay profile

This is a narrow reviewed **archive replay** profile, not a new solver,
native_foc_v1 replacement, generic callback registry or IR 0.2 B1 admission.
The existing code-generated Eq10 native experiment and independent stationary
solution remain the same. The fixed source-specific registry is at the
benchmark boundary (not an installed generic runtime dispatcher).
Its reusable scheduled-current metric lives in oeal.scheduled_current.

```sh
PYTHONPATH=src:. python -m benchmarks.zhang_study_replay \
 --evidence /private/verified-zhang-archive \
 --source-pdf /private/exact-source.pdf \
 --receipt-sha256 PREVIOUSLY_TRUSTED_RECEIPT_SHA256 \
 --case 12000-500-1.0-oracle
```

The three immutable reviewed protocol entries are the existing 12000 rpm
500-gain nominal, 1000-gain clipped, and 500-gain zero-delay negative.
All use 200 us, 1000 intervals, existing 12-substep native archive,
0/-6/-12/-6/0 A reference levels at tick 0/100/350/600/850,
300 V DC bus, exact reviewed source motor parameters and issue-angle
stationary-word convention. Nominal initial hold uses preloaded epoch -1,
not zero differential voltage. The negative zero-delay case uses epoch 0
and explicitly does not satisfy the source delay. The fixture feedforward
is not the author's ESO; the generated model description and its verified
receipt bind the actual algorithm. Physical duty, mechanical endpoint and
bare feedback as an independently measured signal are absent.

Original source PDF bytes are rechecked with the pinned source identity
and the existing complete receipt/model/trace verification is reused before
selecting rows. Recompute validates actual issued dq, conditional fixture
feedforward, stationary applied voltage, issue angle, loaded epoch and
issued clip flag; it independently checks the feedback recurrence,
each native interval endpoint with the independent stationary solution,
and the independent closed recurrence from the known initial state against
the recorded reference. No physical PWM waveform or new endpoint command
is fabricated. All 1000 left-endpoint reference samples and all 1001
current samples (including the real 0.2 s endpoint) are distinguished.
Per-segment vector RMS/peak/tail metrics use left-endpoint reference
assignment; the final current is retained separately, not rescheduled.
The metric is not single-step B1 settling or a source numerical-match gate.

`ScheduledReplayStudy.inspect_model()`, `run_experiment()`, and
`verify_change(result)` expose explicit protected replay operations.
There is no arbitrary gain proposal or runtime callback. Verification
re-reads the local protected source and receipt and re-computes the report
rather than accepting self-reported caller metrics. It is a local trust
model, not adversarial process attestation. The existing IR0.2
`native_foc_v1` and StudyTools dispatcher are untouched. Source scientific,
original author ESO, hardware and B1 acceptance are explicitly not granted.

Actual archived fixture results:
- nominal independent closed-loop difference 2.74416e-8 A; zero clips;
- high gain difference 4.09727e-8 A but four issued clips and Eq25
  disagreement 0.977495 A;
- no-delay difference 6.73020e-8 A yet Eq25 disagreement 4.695435 A and
  wrong loaded epoch. Numerical replay integrity does not establish correct
  source timing or controller performance.

For opt-in actual fixture tests, set OEAL_ZHANG_REPLAY_ROOT to the
authorized archived output, OEAL_ZHANG_REPLAY_PDF to the exact source,
and OEAL_ZHANG_REPLAY_SHA256 to the independently trusted receipt digest.
No source PDF, receipt, trace, or private path is redistributed.
