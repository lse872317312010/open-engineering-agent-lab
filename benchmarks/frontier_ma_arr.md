# Ma et al. ARR source-indexed fixed-speed current prediction

IEEE TIE 73(5), 6619–6632 (2026), DOI 10.1109/TIE.2025.3629372, Chenwei Ma,
Zichun Tang, Wensheng Song, Jiayao Li and Frederik De Belie. Author-uploaded
indexed text (ResearchGate URL in code, Jan 16 2026), university-licensed copyright.
No original PDF bytes, original raw data, author MPC input trace, VDC, timing
log or trained coefficients obtained. The SHA binds independent mathematical notes,
not the publisher or paper binary. No redistribution of paper text/figures.

Source Table I SPMSM R=.71 ohm, L=.0095 H, psi=.421 Wb, p=4, Ts=100 us.
Source N20/N40 and 100/300 rpm; open-loop model prediction shared source MPC
excitation not available. This run uses deterministic own bounded commands
(rich, perfectly correlated voltage, constant voltage); fixed speed, no mechanical
or PWM switching model. No claimed bus feasibility; inertia placeholder unused.
Independent native RK4 electrical holds versus augmented matrix exponential,
including reversed stationary-hold rotation as a negative. Not a conclusion
about the paper's printed Eq1 rotation convention.

A causal previous-N transition window predicts the next one-step current. The
native true current is hidden from the fit; noise is synthetic independent Gaussian
variance 0/.05/.1/.15 A². Output reports error against both truth and noisy next
observation; there is no separate author data or controller. Window endpoints are
explicit, training includes the latest *observed* sample and never future current.
One-point rolling prediction is not independent trajectory-level test or trained
closed-loop reproduction. Standard centered q VIF implementation is one candidate
because indexed Eq22 matrix formatting is ambiguous. Ten consecutive VIF values
are averaged, then Eq26 sigmoid penalty applied; literal Eq18 says [0,1], while
Eq26 permits (0,10). Preserve clamp1 as alternative, not correction. Reject raw
rank-deficient windows even when ridge could numerically invert them: numerical
regularization is not identification. Retain mV recoding and free-intercept
alternatives because raw mixed current/voltage dimensions and intercept penalty
change the regularizer; no unit-invariance claim. Stale-input branch consistently
uses previous voltage in train and prediction. Independent augmented least squares
checks normal-equation predictions, not external data.

Author Tables II/III/IV reported values are context only, not comparable to this
truth-based RMSE or synthetic excitation. No author performance conclusion, no
source error claim beyond separately retained printed penalty-domain conflict,
no original closed-loop or hardware acceptance. Regression and CLI run without
SciPy. `PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_ma_arr`.
