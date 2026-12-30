# Mai angular map energy-admission diagnostic (wave 9)

[Paper DOI 10.3390/machines11080784](https://doi.org/10.3390/machines11080784),
[author FEM dataset DOI 10.5281/zenodo.7866449](https://zenodo.org/records/7866449),
v1 CC BY 4.0. Same exact four operator-provided source files pinned by
`benchmarks.mai_fem_angle_holdout`. Their identity and coordinates are verified
by that adapter, no new source data included. Optional SciPy >=1.12 required
for numeric MAT and cumulative Simpson quadrature. No author code.
Exact wave8 baseline: 46b511415fd904e5054ecfff65e4a0d7566b7e4e plus independently
verified wave8 patch SHA 73f56c4eed68fa3597554c8f85508591cf611c0cf2419d60711a847f465d3075.

```sh
cache=$(mktemp -d)
PYTHONPYCACHEPREFIX="$cache" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. \
OPENBLAS_NUM_THREADS=1 python -m benchmarks.mai_energy_admission \
 --source-root /path/exact-author-files --out /private/new
PYTHONPYCACHEPREFIX="$cache" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. \
OPENBLAS_NUM_THREADS=1 python -m benchmarks.mai_energy_admission \
 --source-root /path/exact-author-files --out /private/new --verify-only
rm -r "$cache"
```

Trusted reviewed checkout, private source/output parent, no per-row raw or
fitted exports, atomic aggregate receipt. Optional exact source tests with
OEAL_MAI_SOURCE_ROOT. Determinism within the same numerical environment only.

## Physical and numeric separation

Amplitude-invariant dq coenergy normalized by 3/2:
`dW' = psi_d did + psi_q diq` at fixed electrical angle. Current polar
coordinates from author GammaDefinition: `id=-r sin(gamma), iq=r cos(gamma)`.
On rated grid (0..360 A peak), chord cell circulation uses endpoint trapezoids,
and interior current differential Jacobian uses centered current-polar
derivatives converted into dq coordinates. Its raw asymmetry and symmetric-part
eigenvalues are observations, not a proof of Maxwell reciprocity or invertibility.

Coenergy increments from actual radial path are cross-checked against radial
at gamma=-180 then angular path (both trapezoid and Simpson). Differences
between quadratures are retained; no extrapolation above rated current or
silent periodic correction. Raw angle and gamma endpoints remain distinct.
FEM mesh and convergence uncertainty are not provided; nonzero numerical
circulation is not proof of physical nonconservation.

With `p=8` and electrical rotor angle theta, incremental torque relative to
zero current is `1.5*p*(psi_d*iq-psi_q*id+dW'/dtheta)`. Compare cross term only,
central difference, and harmonic derivative fitted exclusively on 30 even
rotor samples then evaluated on disjoint 30 odd samples. Source held flux is
used in labeled contrasts; separate pure held-flux prediction uses train-only
fit. Zero-current FEM torque is subtracted as a known reference, not independently
predicted. Periodic zero-current coenergy gauge would require zero net torque
work over a cycle; no mean-removal or seam correction performed.

Fixed-current cycle work independently combines the raw cross flux term
and exact raw flux endpoint delta, source incremental torque work divided by
pole pairs, and reconstructed coenergy storage change. It is not a dynamic
integrated OEAL energy-port simulation. The existing `oeal.energy` module
requires physical integrated source and load works plus storage states;
passing fabricated balance terms would defeat the gate.

No native angle-dependent plant admission: P7 AngleFlux hard-guards at 2 A
and fixes a 4-pole-pair, 5-knot period with explicit endpoint overwrite.
The first nonzero Mai source radius is 10 A and pole pairs 8.
P8 external GradNet map fitting is a 2D dq-only interface, rejects unverified
source convention and requires independent current holdout; it cannot
silently be substituted for a traction angular map. The P7 local 0.1 Nm
reference is reported as a diagnostic benchmark only, not a universal
traction-scale admission threshold.

Required next: independently converged conservative angular potential,
source seam/gauge policy grounded in source uncertainty, withheld current
and angle points, validated torque gradient and invertible flux coordinate
domain, native energy ports with actual integration/refinement. No full paper,
ILC/NN controller or hardware acceptance.
