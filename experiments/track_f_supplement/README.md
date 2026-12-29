# Track F · synthetic supplements

Run from the OEAL root in a checkout with the reviewed Git ancestry and source files.
The [Track F checkout rules](../../docs/track-f-checkout.md) apply. The native reference
is `1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f`. This addition was exercised on the real
integration commit `a452ca6c10ff8b83d24365778fbc82b0a61644bc`. The original adapter and
the fixed discovery inventory stay unchanged.

```sh
export PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m experiments.track_f_supplement outputs/f-extra
python -m experiments.track_f_supplement outputs/f-extra --verify
python -m experiments.track_f_supplement outputs/f-yan --doi 10.3390/electronics13040699
python -m experiments.track_f_supplement outputs/f-yan --doi 10.3390/electronics13040699 --verify
python -m unittest discover -s experiments/track_f_supplement -v
```

Each output directory must be new for generation. The static Yan probe runs with the base
OEAL dependencies. The observer and thermal probes also need SciPy from the research
environment. No credentials, network, author data, training or hardware are used.
Verification rebuilds the selected **supplements only** in temporary storage, checks the
recorded producer against Git, and compares every output byte in the same environment.
Use the same DOI selection for readback. No main four-paper replay is launched.

## Evidence and navigation

The lookup keys are the four fixed F rows of [paper_inventory](../../benchmarks/paper_inventory.py).
`index.html` displays the studies. `index.json` uses `by_doi` and links each result to
a content-addressed OEAL ledger, signal view, charts and local numeric data. The
ledger stores stream descriptors, hashes of CSV bytes and decoded samples, and the
hash of the projection that matches OEAL SI units. Read the single CSV at each
`origin` for actual samples. The projection excludes unsupported units such as H and
A/s. All recorded units are retained. The two thermal views share the same two CSVs.
The selected operator's projection excludes the other operator's signals.

[archive.json](archive.json) pins the five historical CSVs, their schema, the prior scripts
and four native trace and ledger references. The earlier archive is distinct from
the current integration checkout. An optional comparison reads the original supplement
ZIP in place. Supply its local path without extracting it.

```sh
python -m experiments.track_f_supplement outputs/f-extra --verify \
  --archive /path/to/OEAL-Track-F-mergefix.zip
```

The archive must match SHA-256
`50e260b69a4551aff518f70a9dde4b282ed3a00cfd013f97120c3227d3b9d8d0`.
The comparison requires identical columns, shape, commands, discrete decisions and clocks.
Its absolute diagnostic tolerance for remaining columns is 1e-8 in the recorded unit.
Report actual byte equality separately. The earlier complete native ZIP is referenced
by hash only. For an optional comparison of 24 signals against its 250-step legacy CSV,
call `wrobel.run(new_directory, reference=mpc_directory)` with pathlib paths to a fresh
output and the original `replay/existing/mpc`. The normal command checks only the
pinned action digest for this older control sequence.

## Experiments

* **Wróbel** uses the existing synthetic OEAL joint, gains, objective, candidate pairs
  and 5 ms period. The center observer or inverse-cost fusion chooses two moves from
  the old state. Each pair forecasts u,v,v and checks both speeds ±0.8 and shaft torque
  ±0.6 p.u. at steps 1–3. Only u is applied. Delayed observers read the previous u,
  initially zero. All four live loops choose independently. Actual margins refer
  to sampled endpoints. The rejected pairs at tick 21 are kept with no fallback.
  Momentum and relative shaft oscillation independently check predicted paths.
  This differs from the earlier figure-driven playback and the paper's 500 µs solver.
* **Yan** uses the OEAL FOC fixture and eight synthetic (id, iq, mechanical speed)
  combinations at each of two saturation strengths. With D = diag(1, ½), s = iᵀDi,
  k = αL/I², use co-energy per 3/2 equal to ψ id + L iᵀi/2 − ks²/4. Its Hessian
  J = L𝟙 − k(sD + 2(Di)(Di)ᵀ) has minimum eigenvalue ≥ L(1−3α) inside the
  current disk. The native constant-coefficient derivative is compared at the same
  voltage and torque. Complex-step derivatives and a separate finite-difference
  Hessian check the local balance. No trajectory is integrated. In particular, the
  naive extension λd = ψ(iq)+Ld id and λq = Lq(iq) iq of the published static fits
  gives unequal mixed derivatives d and 0. This rules out that particular reciprocal
  extension without invalidating the published one-dimensional fits.
* **Kirchgässner and Sheng** use the native six-node held-power network at 25 °C.
  Twelve 0.5 s transitions excite the six known SI power ports separately. For
  temperature rise x, recover A,B in x[k+1] = A x[k]+B p[k] using training-only
  scales. For the grounded passive network, BG = I−A and log(A)/0.5 = −C⁻¹G.
  A separate 200-step constant-power holdout checks the frozen one-step map. Euler
  rollouts of four internal temperatures share the two observed external boundaries
  and start from measured targets or ambient. The TNN port uses the benchmark's /100
  scaling. The OLTEM port uses SI variables. Their kernel is shared. MATLAB-style
  shifted initialization consumes the first scored target and is excluded from the
  two strict scores. Joint scaling of C, G and power is unidentifiable without SI
  power calibration. This fixture assumes all six temperatures are observed for
  calibration. It does not establish identifiability on a measured four-target motor.

[scope.json](scope.json) records primary source links, version and license gaps, and
the requirements for comparing original paper results. No dataset version is inferred
for Sheng from Kirchgässner's code. All checks are numeric. There are no new Lean
claims. Every DOI retains `scientific_acceptance=not_evaluated`,
`closed_loop_admission=blocked`, and `paper_reproduced=false`.
