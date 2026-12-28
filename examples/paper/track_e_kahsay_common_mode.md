# Kahsay observer common-mode cancellation: independent conditional diagnostic

Source: [Kahsay et al., *Energies* 18 (2025), 1914](https://doi.org/10.3390/en18081914),
§2 Eq. 1, Fig. 4, Eqs. 6–8; CC BY 4.0. Their cited
[ref. 63, *Energies* 17 (2024), 4786](https://doi.org/10.3390/en17194786)
has Fig. 6 and Eqs. 19–23, with the three correction factors contracted
into a cubic pole polynomial. Ref. 63's Fig. 6 visibly omits the electromagnetic
torque input, although §3 describes feeding both speed and drive torque to
the observer. Also, Eq. 23 uses the subscript 4 where the figure and Eq. 19
use 3. These are textual/diagram inconsistencies, not evidence of how the
authors' software was actually implemented. Neither source resolves the
target paper's missing observer settings, input trajectory, or author code.

In the conditional implementation from Eq. 1, let error v = w1−h.
The observer equations are T1 h' = me−m+q1 v, m' = d+q2 v, d'=q3 v.
Substitution gives T1 v' = m−ms−q1 v, and thus the estimator error
coordinates depend on actual shaft torque ms but not separately on me.
This is structural; there is no assertion of perfect estimation or of
unchanged shaft trajectory when mechanical parameters change.

Construct two synthetic experiments A and B, initially at rest, with
identical ideal two-mass plants. Use a smooth electromagnetic torque and
opposing load pair (inputs in code). In B add an independent smooth common
torque delta to the motor and subtract (T2/T1) delta from opposing load.
From Eq.1, both motor and load acceleration changes then equal delta/T1.
The flexible shaft experiences the same twist and torque history. The
correction defined above must give identical estimates across A/B.
A separate reduced-coordinate observer integrated alongside the native
plant evaluates all recorded m,d sample residuals. Compare the literal
Fig. 4 numeric wiring as a counterexample only: its torque addition to the
rate equation is not dimensionally valid without an unstated conversion.

Use the original OEAL native joint binding, RK4 0.5 ms and 0.5 s history,
artificial 1 Nm and 1 rad/s reference bases, exact T1=.203 and Tc=.0026.
Test T2=.285/.570/.855, candidate (a,p)=(1,90) from the E companion study
and illustrative (.7,100); no parameter fitting. A negative control uses
a 5% **observer-only** motor inertia error, with the plants unchanged.

Six cases: max actual shaft difference 4.54e−14 Nm, peak common-speed
difference 0.325 rad/s, peak input torque difference 0.423 Nm. Maximum
conditional estimation difference 5.21e−14 Nm; literal numeric difference
0.456–0.464. Reduced-coordinate residual <=3.41e−13. The absolute
conditional shaft tracking errors in these histories are 0.059–0.082 Nm,
so common-mode cancellation is not an accuracy proof. 5% T1 mismatch
breaks cancellation (shaft estimate gap 0.0233 Nm).

This resolves only the **conditional input-location requirement** under
Eq. 1 and identifies an independent falsifier for literal wiring without
choosing a reference shape. Do not modify either source note or its pinned
hash. The earlier closed-loop startup mismatch remains and its author
configuration remains unknown. No scientific acceptance or runtime admission.

From an OEAL tree containing Track E:
```sh
PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_track_e_kahsay_common_mode.py'
PYTHONPATH=src:. python -m benchmarks.track_e.kahsay_common_mode /tmp/new-empty-path
```
The JSON and CSV evidence are standalone diagnostics; they must not
replace the existing paper-level evidence ledger or change admission.
