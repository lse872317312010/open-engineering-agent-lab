# Li/Song ACSMDO FCS-MPCC: scoped native electrical replay

Source [Energies 19(23), 5672, 2026](https://doi.org/10.3390/en19235672),
[reviewed exact publisher HTML](https://www.mdpi.com/1996-1073/19/23/5672).
Source binary PDF and original author raw data unavailable. The formulas
are a reviewed technical transcription, not a hash-attested PDF, author
code, or hardware result. The original paper runs 1.2 seconds with a 1500 rpm
speed command and 5→15→10 Nm load steps; its speed PI, loaded-start,
noise, full current/THD metrics and hardware are outside this fixture.

Use trusted local OEAL checkout, Python and NumPy, existing output parent,
fresh output directory, and a fresh interpreter/cache. See source module's
reviewed dependency SHA-256 identities. No network or author files required.

```sh
PYTHONPATH=src:. PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
python -B -m benchmarks.frontier_li_fcs_mpc --output-dir /local/fresh-result
PYTHONPATH=src:. PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
python -B -m benchmarks.frontier_li_fcs_mpc --output-dir /local/fresh-result --verify-only
PYTHONPATH=src:. PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
python -B -m unittest discover -s tests -p test_frontier_li_fcs_mpc.py -v
```

The CLI atomically publishes result.json, trace.csv, receipt.json after
checking the staged inventory; --verify-only independently reruns and
compares exact bytes, rejecting extra files, symlinks and tampering.
Determinism is within a trusted same runtime and code version. The receipt
pins output files and the reviewed native dependency identities, not a
hostile host or the original paper's PDF.

## Native model boundary

Table 1/2/3 use R=.245 Ω, L=.84 mH, ψ=.13 Wb, p=4, J=.00277 kg m²,
B=.002 Nm s/rad, Vdc=310 V, Ts=20 µs. Eight mismatch variants plus nominal
are fixed in source. Four comparison branches: conventional, CSMDO,
ACSMDO and a matched-gain fixed-reaching-law control. Source observer
gains C/k1/k2 are d/q 522.364/371.399/1267.627 and speed
765.734/492.958/1306.622, α=.335636, β=3.892866. Fixed baseline:
d/q 700/450/1500, speed 700/1000/2000. Numerical scales 1 A / 1 rad/s.

The pole pairs and rotor state define electrical speed from imposed
1500 mechanical rpm. Zero initial currents, measured-speed observer
initialization, zero observer disturbances, initial zero switching state.
Synthetic synchronous current reference steps convert 5→15→10 Nm into
nominal q reference at ticks 0/300/600. They are **not** the original
mechanical load transient. The fixed-speed electrical projection imposes
speed; a balancing load is supplied only for independent Eq10 same-state
mechanical disturbance algebra. Actual mechanical dynamics are not
integrated.

The switching-state queue applies the previously selected candidate;
new candidate selected for the next interval. Fig1's 000/100/110/010/
011/001/101/111 index order and amplitude-invariant Clarke/Park are checked
against independent stationary complex vectors. Updated observer current
and speed use simultaneous old-state Euler by Eq24, measured cross-coupling,
and predicted speed/disturbance in Eq25. The angle uses measured speed
and one-sample lead; synchronous reference is held. L1 cost in Eq27
includes both axes, with deterministic first-index tie handling.

Native plant uses existing `benchmarks.reproduce_hu_fscd.advance_electrical`
and OEAL PMSM RHS/RK4 (four 5 µs subdivisions, not the paper's midpoint).
Independent analytic complex stationary-voltage held-interval solution
checks every native endpoint. Independent candidate-cost and Eq10 algebra
use the same sampled states; they are local reference checks, not a second
full independent closed-loop simulation. Per-tick current, estimate,
applied/selected indices, predictions, costs, and local reference error are
retained. Guard thresholds (100 A per-axis, 1e8 estimated disturbance,
1e5 rad/s estimated electrical speed) are arithmetic limits, not safety
requirements.

## Limited findings and retained negatives

36 cases, 900 ticks each, 32400 intervals/129600 RK4 substeps. Previous
reviewed trace SHA256 `9679eeb980b0d59d2736bf4abd5ba1177a64f427cf5782fa4f5d9c3ab6c67577`.
The report records whether byte identity with that historical trace holds
rather than silently updating a pin. Independent endpoint current reference
error previously 6.22e−11 A. Across eight mismatch cases ACSMDO improves
only two, worsens six, versus conventional in this short fixed-speed
fixture. Combined-low matched-fixed peaks above 60 A. Preserve these
negative outcomes; do not equate this scoped result with the paper's
reported average improvements.

Eq18–23 separately check continuous lower bounds and conservative
sampled-sector endpoint norms from the paper. With η=.15 and sector
|s|≤2 the endpoint contraction factors are ~.99305332 electrical and
.99799957 speed. The proof is **local** and requires residual and initial
conditions to hold separately. Isolated adjacent voltage-state increment
with Lactual=.5L (~246031.75 A/s) or 10 Nm load increment (~14440.43 rad/s²)
far exceed the respective isolated sufficient increment budgets at zero
plant residual (~4.736 A/s, 3.028 rad/s²). Those are deliberately selected
isolated components, not estimates of the complete real switched residual;
no global switched proof or hardware claim.

Scientific acceptance remains not evaluated, original experiment reproduction
and hardware validation false. The trace files are synthetic native
model evidence only.
