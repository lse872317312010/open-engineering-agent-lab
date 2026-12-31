# Jakobeit fixed-reference stratified source witness

DOI 10.1109/TPEL.2023.3256424; existing exact pinned author assets, selected actors
and saved contexts. Existing indexed author AAM is not VOR PDF bytes. No author
program or arbitrary pickle execution, no retraining. Existing source adapter
performs all source pin/shape and safe tensor checks. The original code contains
an episode seed counter, but actual stochastic Wiener reference trajectories
are unavailable; fixed references and phase=0 remain conditional independent
experiments, not author Table VI repeated test.

Before any model output, split source indices 4–19999 by speed sign, absolute
speed <0.5/≥0.5, initial current norm squared <0.5/≥0.5 and reference norm
squared <0.5/≥0.5. Select the middle source-order index in each nonempty stratum.
All 16 strata, 50 held-out motor parameters and four identical matched branches
(MRL, RL-AM, MRL zero-context, printed observation-order negative) yield 3200
episodes with 50-attempt denominator. Report current-circle stops, no restart
or post-stop reward, initial/actor/nonfinite guards and actual executed ticks.
Use existing native fixed-speed PMSM Euler with phase clipping and independent
normalized one-step reference at every executed step; independent scalar actor
at first tick. No switching inverter, hardware or safety certification.

Actual 800 episodes each:
MRL 133 stops / 35008 ticks / fixed-50 reward .08072647;
RL-AM 159 / 34509 / .07105823;
zero-context 363 / 27171 / .05359772;
printed-order 785 / 7305 / .01073487.
Initial, nonfinite and actor-domain stops zero. Max one-step discrepancy
2.44249e-15 pu, actor first tick 1.88847e-6. Fixed-50 means are not
population estimates (equal stratum weights) and are not original paper
scores; fewer stops in this test cannot establish hardware advantage.
Matched comparisons retain counterexamples: MRL vs RL-AM reward improves
683 and worsens 117; MRL completes where RL-AM stops 88 times and stops where
RL-AM completes 62 times. No claim of pointwise dominance.
The output records exact runner/dependency SHA pins and runtime versions.
A new result requires a fresh canonical non-source-local path; directory-anchored
exclusive staging and atomic no-replace linking prevent partial publication. Append
`--verify-only` to regenerate the bounded deterministic result and compare
all bytes without changing the existing file.

Run:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.jakobeit_stratified \
  /authorized/source --out /local/result.json
OEAL_JAKOBEIT_STRATIFIED_RESULT=/local/result.json PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_jakobeit_stratified.py
```
