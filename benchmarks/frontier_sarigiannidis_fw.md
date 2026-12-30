# Sarigiannidis field-weakening: prescribed-speed native feasibility fixture

Source: Sarigiannidis et al., *Advanced Control Techniques for Wide-Speed-Range
Sensorless Permanent Magnet Motor Drives*, Energies 19(24), 5979 (2026),
[DOI 10.3390/en19245979](https://doi.org/10.3390/en19245979). Publisher
Table 1 and Section 3.4 Eqs. 28–29 were checked online. The program pins a
technical transcription, not original PDF bytes. Author raw records are absent.

## Run locally

From a reviewed OEAL checkout with the existing Python dependencies:

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_sarigiannidis_fw > receipt.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_sarigiannidis_fw --trace-only > trace.csv
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_sarigiannidis_fw --verify receipt.json --verify-trace trace.csv
PYTHONPATH=src:. python -m unittest discover -s tests -p test_frontier_sarigiannidis_fw.py -v
```

The default command emits only JSON; trace-only emits CSV. Verification
recomputes all 72 cases rather than trusting the saved JSON; trace verification
is exact-byte comparison against the recomputed CSV. No author files, downloads,
new physical plant or hardware access. The pinned OEAL native modules are
checked before replay. Deterministic bytes refer to the reviewed environment,
not hostile-host or arbitrary runtime attestation.

## Source boundary and fixture

- Table 1 gives Ld=Lq=0.215 mH, p=5, Kt=0.14 Nm/Arms, 16 kHz PWM and
  3000 rpm rated speed. Kt with a peak-dq torque convention defines
  flux linkage Kt/(1.5*p*sqrt(2)); input RMS current is converted with sqrt(2).
  These are documented conventions, not proof of the author's exact normalization.
- The printed resistance 0.04 mOhm is evaluated literally (40 microohm).
  A **separate** 40 milliohm unit hypothesis is also evaluated, with 1000x
  larger PI integral gain; no assertion of a paper error.
- Sweep: 36/48 V, 20/40/60 Arms, two resistances, ±3000 rpm (motoring q
  sign), and three reference allocation branches. Each case starts from zero,
  uses 400 periods at 16 kHz, 8 existing RK4 substeps, ideal rotor angle and
  prescribed speed. Inner PI bandwidth 800 Hz, exact R*target and measured
  model decoupling are synthetic fixture choices, not source gains.
- Each interval holds a stationary voltage vector from existing average
  SVPWM with inverse Park at the midpoint. The separate stationary rotating
  back-EMF exact solution checks each native electrical interval from the
  same initial state. It is not a second independent complete closed-loop run.
- Branch `none` retains id=0 and the requested q current. `eq29_radial`
  limits q before the source square root, uses the printed resistance-neglecting
  expression and a synthetic radial current projection. Source Fig. 8
  also requires a voltage-feedback regulator, which is **not** implemented.
  The `full_R` comparator instead solves the exact-R voltage/current circle
  intersection with synthetic 1.5% headroom, using exact plant parameters.
  It is not attributed to the paper.
- Explicitly retained infeasible steady-reference cases: no FW 20/24,
  Eq29 + radial 8/24, full-R 0/24. In the 36 V/40 Arms, 40 mOhm case,
  the source feedforward candidate demands 21.060 V versus 20.785 V limit;
  full-R needs 20.473 V. Both trajectories run, so completion is not
  feasibility. The CSV carries each held command, duty, actual end current,
  local exact error, feasibility, saturation and guard status.
- 25 ms is not a settled-state guarantee; tail averages use only the last
  100 completed periods. Reference current limiting and sampled guard are not
  intersample or actual hardware overcurrent protection. No PLL, observer,
  speed or loading loop, detailed switching, author gains, original torque-speed
  results or independent hardware acceptance is claimed.
