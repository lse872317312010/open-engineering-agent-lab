# Li/Song ACSMDO: source-defined free-shaft load sequence

Existing DOI 10.3390/en19235672, Energies 19(23), 5672. Publisher CC BY VOR,
21 pages, 3,149,911 bytes SHA-256
`0ee9c88bd9ef2b4b2662b7fd297698ebc4d03279e378cf4079e6873d7a8478f8`.
Operator supplies an exact lawful local PDF, not committed here. Standard OEAL
strict ingestion succeeds and the raw extracted text is separately pinned.
This complements the prior fixed-speed synthetic equivalent-load benchmark;
it does not replace that experiment or claim fully reproduced author results.

Run offline with `PYTHONPATH=src:. python -m benchmarks.li_acsmdo_source_load
--pdf /operator/source.pdf --output /operator/new/result.json`.

Pages 11–13 give zero initial state, 310 V, 20 µs control, 5 µs midpoint
plant integration and 10 µs recording. Nominal R=.245 Ω, L=.84 mH,
flux=.13 Wb, p=4, J=.00277 kg m², B=.002 N m s/rad. Source speed
PI Kp=.17756 A/rpm, Ki=8.8782 A/(rpm s), q limit ±30 A, conditional
integration; output from old integrator and inward-release criterion are
explicit implementation choices, not source-disclosed update order. Reference
1500 rpm; load 5 Nm from startup, 15 at .4 s, 10 at .8 s. Seven branches
through 1.2 s, including nominal ACSMDO, conventional/fixed/adaptive combined
high, low inductance conventional/adaptive, and adaptive 30 µs implemented delay
with the predictor kept at one period. No voltage/inertia/observer retuning.
The CSMDO and ACSMDO reuse the previous source Eq17/24/25 implementation,
using actual sampled applied state, simultaneous old observer updates,
nominal gains, measured angle advance and held dq current reference.
First-index switch-vector ties are conditional. 30 µs actual delay switches at
10 µs within each tick, queued k−2 then k−1; this is an explicit negative.

Each branch has 60,000 control ticks, 240,000 midpoint substeps using the
native PMSM derivative and actual stationary-vector Park at each midpoint.
Independent reference rotates into stationary alpha-beta, integrates the
nonlinear joint electrical/current and shaft equations with 1.25 µs RK4 on
every 200th tick, both half holds; errors are *local integration truncation*,
not full independent trajectory comparison. State error order [A,A,rad/s,rad].
Independent analytic candidate costs checked every tick against native Park.

Tables4/5 and Fig8 are published source aggregates, not raw data. The two
metric epochs are deliberately retained: 10 µs record compared with 20 µs
controller samples. Half-open windows and held references; settling is sampled
and remains in-band until .6s with ≥20ms minimum; 512 points/revolution,
THD harmonics 2–50, complete revolutions only; switching count per six times
window duration, not PWM frequency. The source exact metric implementation,
PI update order, floating tie policy and raw MATLAB trajectory are unavailable.
Small source numerical differences are not acceptance tolerances. THD failures
remain even when current RMSE is close; controller-only epochs produce very
different metrics. Nominal prediction RMSE is compared with source p17 values.
No source author code/trajectory or independent hardware validation is claimed.
