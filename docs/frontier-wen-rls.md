# Wen IPMSM RLS source-scoped replay

Wen, Chen and Yu, *A Model Predictive Current Control for Interior PMSM Based on
Least Squares Parameter Adaptive Feedback Correction*, Energies 19(16), 3745
(2026), DOI [10.3390/en19163745](https://www.mdpi.com/1996-1073/19/16/3745).
Exact publisher HTML was read, not the PDF bytes. The embedded source digest
identifies a typed equation transcription, not publisher bytes.

Run from the repository root:

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_wen_rls
```

The fixed witness runs 200 and 600 rpm, three imposed current trajectories each,
600 stationary voltage holds at 100 µs (four native RK4 substeps each). Native
`MotorParameters`, `state_derivative`, and the Hu fixed-speed electrical stepping
helper are reused. NumPy-only independent augmented linear state-transition
matrix provides an exact-hold comparison to numerical precision. The OEAL
source/algorithm compiler also evaluates stateless Eq.11 in SI.

Source Table 1: Ld=21.6 mH, Lq=39.7 mH, PM flux=.92 Wb, five pole pairs,
Ts=100 µs. Section 5 nominal controller inductances are 10.8/59.55 mH,
P0=10000I, lambda=.995, correction bounds ±50% (relative to the Table 1
inductances in this fixture). The source does not specify R or DC-link
voltage in Table 1; **R=.3 Ω is synthetic**, inertia is an unused placeholder
for fixed speed, and an unlimited ideal terminal-voltage source is assumed.
The three current commands are imposed by inverse exact hold, not by an
MPCC implementation. Only 200 rpm -5 A d, 10 A q is source simulation
condition; id=0, rich excitation and 600 rpm are counterfactual diagnostics.
The author's 600 rpm hardware condition includes 75 Nm loading and an
implementation timing report of about 32 µs, not recreated here.

Eq.11 model-minus-plant mismatch ΔL is [-10.8,+19.85] mH, to subtract from the
fixed controller model. The exact Euler-equivalent voltage is constructed
from native endpoints and true assumed R/flux/L; it is an oracle, not a
deployable measurement. The stationary hold's start/midpoint/stale dq
epochs intentionally differ. Offline block RLS applies lambda once per
two-row tick, and projected/unprojected estimates are separately retained.
The independent exponentially weighted batch normal equations provide a
numerical conditioning cross-check; a prior rank-deficient literal Eq.18
branch exceeded 1 µH agreement and the maximum is reported rather than
forcing a false universal pass.

All 54 cases remain in output, including zero-d rank deficiency, half-R,
half-flux and voltage offset confounding, and literal Eq.18 diagonals
using prediction error or PI-compensated prediction error (Kp=1,
Ki=1/(10Ts), old-state integration). These literal alternatives are not
the full author model-update/PI controller, nor proof of a source firmware
bug. Eq.5 literal radical lacks the squared inductance difference, is
dimensionally inconsistent and becomes negative from 5 A; corrected
candidate is separately reported using squared difference. No silent
correction. Author R/DC bus/switching timing, raw waveforms and actual
hardware implementation remain unresolved and raw data statement is
nonpublic. All full-loop, original numerical performance and hardware
acceptance gates are explicitly not evaluated.

Trace CSV is returned as bytes from `replay()`. The default CLI emits strict JSON;
`--trace-only` emits the complete CSV, and `--verify receipt.json --verify-trace trace.csv`
independently recomputes and checks the saved outputs. Projected RLS does not claim
an unconstrained batch comparison; that field is reported only for the unprojected branch. No new dependencies, no separate native solver, no
Simulink or CI activity. Numerical checks are bounded evidence only.
