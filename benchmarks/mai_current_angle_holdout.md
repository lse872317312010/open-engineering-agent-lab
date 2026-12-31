# Mai current-coordinate and rotor-angle FEM holdout

DOI 10.3390/machines11080784, author data DOI 10.5281/zenodo.7866449.
Same exact operator-private four inputs and original source axis checks as
`mai_fem_angle_holdout`; publisher PDF bytes still unavailable. No raw
data export. This is a static surrogate comparison, not a new source
measurement or a conservative energy model.

Predeclared split: 342 raw train current-coordinate rows (324 distinct
physical current coordinates, since the two raw seam endpoints share a
physical direction at each of 18 radii) (gamma -180 to +180
in 20 degree increments, 20 to 360 A in 20 A increments), each at 30 even
rotor indices 0..58. 306 test points (gamma -170..170 by 20 degrees and
30..350 A by 20 A), each at 30 odd rotor indices 1..59. Both coordinate
sets and rotor angle sets are disjoint. The 0 A duplicates, 10 A lacking
nonzero lower bracket, rotor endpoint60, and all above-rated points are
excluded. Raw +/-180 gamma points remain separate train boundaries; 34
test APs adjacent to either boundary and 272 interior APs are separately
reported. No periodic wrap or endpoint overwrite. Source absolute time
ambiguity from previous benchmark remains; angular index only.

Bilinear current interpolation of four neighbor training waveforms then
orthogonal projection onto DC,6,12 rotor harmonics (source phase harmonic
orders from prior benchmark); linearity makes projecting each corner first
equivalent. Independent scalar corner sum parity 8.53e-14 in mixed numeric
units. Compare all 30 against current-interpolated mean; linear rotor
interpolation only over common first 29 held phase indices, excluding
last odd index rather than using untrained endpoint or wrap. No selection
or tuning on holdout. Torque is separately fitted from author FEM torque,
not derived from the flux fit or a conserved potential.

9180 held evaluations: harmonic all RMSE psi_d/psi_q =
0.000258893/0.000378540 Wb and torque 2.111060 Nm; peak errors
0.000837686/0.001144037 Wb and 9.191524 Nm. Common 29 harmonic versus
linear RMSE 0.000258912/0.000321073 Wb, 0.000379734/0.000454252 Wb,
2.113608/2.807988 Nm. Per-AP 19/36/94 harmonic cases are worse, no ties.
Seam-adjacent versus excluded torque RMSE 2.33745/2.08103 Nm. These
are numerical FEM grid interpolation errors, not physical uncertainty.
No claim of global accuracy outside the checked domain.

Existing compiled OEAL Eq3/4 fixed-speed voltage calculation at 820 rpm,
8 pairs: all 9180 arithmetic evaluations, independent stationary derivative
then inverse rotation parity 1.59e-14 V. Peak magnitude 64.8233 V, zero
conditional 330 V bus circle violations. Derivative and source voltage
have no original independent truth; this does not certify them. No full
native plant, current loop, controller, paper ILC/NN, original hardware,
or source physical validation. Prior energy/holonomy negatives unchanged.

Trusted interpreter, reviewed checkout and nonconcurrent source directory,
explicit private output. No overwrite, regular/bounded verification.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.mai_current_angle_holdout \
  --source-root /private/exact-mai --out /private/fresh.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.mai_current_angle_holdout \
  --source-root /private/exact-mai --out /private/fresh.json --verify-only
OEAL_MAI_SOURCE_ROOT=/private/exact-mai PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_mai_current_angle_holdout.py
```
