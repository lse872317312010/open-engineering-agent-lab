# Formula-conflict witnesses: Choi and Zwerger

These scripts reproduce *synthetic numerical witnesses*, not the authors' experiments.
They use the existing OEAL PMSM plant and no new dependencies, workflows or third-party
raw data. An implementation hypothesis that passes these tests is not an author-confirmed
erratum or a formal paper acceptance.

## Choi et al. 2024: current-control sign

Publisher: <https://doi.org/10.1038/s41598-024-77701-2>.
Source locations: equations (6), (8)–(16), (22); experimental setup and gains.

The paper defines error as reference minus measured current, yet the printed
proportional term in (11) has negative sign. Substitution in (10) contradicts
the tracking sign in (6)/(22). Also, the extracted equation (14) is dimensionally
inconsistent with the observer derivative in Lemma 1. The latter motivates the
algebraic disturbance estimate z + l L0 i, and the continuous identity from (13)
is its derivative equal to l(d − d_hat). The benchmark uses that same algebraic
relation in both branches, separate d/q voltage inputs from (9), and nominal flux
from (9). The experiment changes only the proportional sign.

Published prototype parameters (700 W), published model-plant mismatch factors,
15 V bus, 0.1 ms sampling, 30 Hz initial bandwidth and published tuning constants
are used. The 2 A pulse and fixed 500/1000/2000 rpm initial conditions are
synthetic. The controller has explicit Euler state updates and average dq voltage
holds with zero calculation delay; RK4 resolves the canonical physical PMSM.
Observer receives the limited applied command. A 30 A boundary ends a failed
simulation; it is not a hardware protection loop.

Literal sign fails at 8.3/5.4/3.3 ms respectively. Proof-consistent candidate
completes 1200 ticks each with zero clipping and q-axis steady RMS below 2.1e-6 A.
8/16 plant subdivisions agree below 3.21e-9 A; continuous DOB identity residual
below 5e-12 V/s. CSVs preserve requested/applied voltage and disturbance residual.
JSON also records terminal current and time of negative cases. The source's
exact author implementation, switching dead time, real digital delay, noise,
loaded initial equilibrium, raw figures and practical robustness are unverified.

## Zwerger/Mercorelli 2025: EKF stationary consistency

Publisher: <https://doi.org/10.1016/j.isatra.2024.12.037>.
Authorized institutional PDF:
<https://pubdata.leuphana.de/server/api/core/bitstreams/8e95230d-1069-4407-b4d3-de0250bbaaac/content>.
Source locations: (43)–(44), (60)–(65), Listing 1 lines 33–35 and 67–68.

The body propagates inductance using polynomial derivative times current slope;
the listing assigns its slope-named variable to next current instead. The listing
also swaps the names of the current and inductance variance outputs under MATLAB
linear indexing for state [current, inductance]. The script tests the state
transition discrepancy and validates each branch's Jacobian by central differences.
No original MATLAB code is incorporated; the independent Python witness states
the two mathematically different recurrences.

At exact locked-rotor equilibrium (R=.5 Ω, L=.005 H, 2 A, 1 V), OEAL's physical
current derivative is zero. A synthetic nonzero polynomial derivative and
1000 noiseless current measurements expose the difference: the body stays at
5 mH, while the literal listing branch estimates 4.988585 mH despite current
estimated at 2.000028 A. A low current residual therefore does not establish
correct inductance. This is not the original HIL setup or proof of actual author
implementation. Full MTPA and dual-EKF nonlinear map/HIL data and author
clarification remain pending.

## Reproduce locally

From the repository root (installed project or `PYTHONPATH=src:.`):

```sh
PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_formula_conflicts.py -v
PYTHONPATH=src:. python -m benchmarks.choi_sign_witness --output /tmp/oeal-choi-witness
PYTHONPATH=src:. python -m benchmarks.zwerger_stationary_witness --output /tmp/oeal-zwerger-witness
```

The generated data stays outside the repository. Successful witness checks must not
promote either paper's formal model-confirmation status.
