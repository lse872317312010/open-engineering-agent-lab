# Zwerger digital-only archived-case navigation

The fixed24 group D paper DOI 10.1016/j.isatra.2024.12.037 retains its
existing historical row. The optional common three-layer navigator binds the
reviewed portable confirmation ledger
`71c21dfc40db593d379637a413ff4e32ebd168c2f57041362fd3cd5f4c885c90`,
exact privately held PDF and tracked synthetic input fixture
`9e61863be67d77fb992f3eba885b0355e54566d01329ff154f078713c146ddc2`.
No original PDF/figure/CSV is embedded or redistributed.

Case `body-full-tuned-d-150` is the completed historical synthetic d-axis
EKF, full fitted curve, high torque, λ=−600 s⁻¹, electrical speed 150 rad/s,
200 executions, Ts=100 µs. The actual recorded execution time is 0–19.9 ms.
Four archived synthetic input ports, five digital-before states and 19
equation ports link to source anchors, nine unit-bearing parameters and
actual same-execution curves; the five atomic update equations map to
digital-after states. All 800 native-fixture input equalities, 1000 digital
state transitions, 1000 continuity checks, and 800 output-equation
equalities are verified against the pinned source-bound model and ledger.
The independently reviewed source transcription is not the original PDF
text. Exact PDF identity is rechecked without rasterization.

This is a digital execution view, not a physical plant trajectory, ADC
measurement, physical voltage/sample timing, terminal physical interval,
author-identification or hardware validation. The separate 450 rad/s
untuned case stopped at 18 steps and cannot inherit this case's confirmation.
Planner, native integration and previous behavioral revalidation are not
rerun; the archived specification is recompiled to check source/model identity.
The former aggregate remains unchanged unless the new option is explicitly
selected. Mixed units never share a chart; scientific ranges are printed
beside the common chart helper's rounded ranges.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_experiments \
  --catalog /private/canonical.json --include-historical \
  --local-zwerger-confirmation /private/confirmed-root \
  71c21dfc40db593d379637a413ff4e32ebd168c2f57041362fd3cd5f4c885c90 \
  --local-zwerger-port-links /private/source.pdf body-full-tuned-d-150 \
  --output /private/fresh.html
```

`OEAL_ZWERGER_LINK_ROOT` and `OEAL_ZWERGER_LINK_PDF` select the exact
operator-local fixtures during the small normal/minimal test suite.
No additional dependency is required by the navigator.
