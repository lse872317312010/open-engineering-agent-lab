# Yepes H9 continuous-angle voltage enclosure (selected author LUT nodes)

Existing IEEE TIE DOI 10.1109/TIE.2026.3688838, author supplementary
dataset DOI10.5281/zenodo.21041609, CC BY4.0, recorded commit
e0bb5cfcda9f1de821622021e883eb972970841c. Exact existing five local
files checked by prior source decoder (byte SHA256 and Git blob ID);
the MATLAB script is read only, not executed. No source PDF bytes,
original firmware, Simulink, actual hardware waveforms, or raw author
data redistribution. Prior reviewed decoder and result exact hashes
required: 7824b830... and 7f0a41cc... . Prior full-grid 50-point, dense
subset and separate continuous **current-only** results are unchanged.
This is static voltage feasibility for a subset, not a native controller
or a verified inverter switching trajectory.

## Source voltage and topology conventions

Author script nk=6, Sym=1, P=5, topology=0, R=1.4Ω,
L harmonic families h=1,3,5,7,9 from symmetric VSD map: 12mH for
h not a multiple of 3, 9.4mH for h=3,9. The VSD map also has a
11.3mH even-axis pair not excited by H9. The source 290V peak
constraint in topology0 uses positive V1−V4 (opposite phase),
sampled at 50 angles per electrical cycle. Topology0 in source can
mean single-neutral star **or** open-end windings with two isolated
six-leg converters. All absolute line-to-line differences are a
necessary voltage-span diagnostic for a conventional common-bus
single-neutral topology if a free common-mode offset applies; they
are not assumed an identical architecture-specific constraint for
dual isolated open-end converters, separate neutrals or H-bridges.
No actual DC-link/switching/headroom/neutral access inferred.
The normalized back-EMF is per mechanical speed (source README),
so multiply by electrical speed divided by pole pairs, not by the
electrical speed directly.

## Independent continuous-angle bound

For each phase offset φ, current harmonic
i = Σ(r_h cos(h(θ−φ)) + s_h sin(h(θ−φ))).
Voltage harmonic coefficients A_h=Rr_h+wL_h h s_h,
B_h=Rs_h−wL_h h r_h. Add w/P times exact piecewise-linear
author EMF. The 126 angle samples have 125 intervals; first/last
EMF both exactly zero. Require monotonic [0,2π] and exact equal
endpoint values, never silently repair the seam. Include every
shifted phase knot modulo 2π and the two endpoints: exactly 750
intervals with maximum width .008377580409574037 rad. The EMF is
affine inside each interval; on each line pair with separation m
the harmonic second derivative magnitude is bounded by
Σ 2|sin(hmπ/6)| h² hypot(A_h,B_h). Thus on each subinterval the
deviation from the endpoint chord is ≤ M₂ Δθ²/8, including a bound
for the absolute value and the maximum across all 15 unordered
line pairs. Use all endpoints for a sampled lower bound and
the curvature correction for the upper, explicit 1e−7V numeric
margin. Exact-arithmetic interpolation inequality with numerical
allowance, not directed-rounding-certified interval arithmetic.
Use 32 subintervals per actual knot interval, allow 64 only
if the width >.001V or a threshold is unresolved. Independent
direct VSD phase inductance matrix, harmonic current and derivative,
manual piecewise EMF interpolation on 3600-point grid; compare
instantaneous voltage and peaks separately. Independent grid peak
is a lower witness, not a second upper enclosure. Do not infer
author error from the diagnostic.

## Selected cohort and actual numerical result

217,313 source-valid nodes, 1,166 source boundary nodes. Select
128 evenly distributed boundary nodes, 32 each closest to 290V
in a predefined 256-point distributed boundary candidate pool
using source50 positive opposite and all-line abs respectively.
Include six prior coarse/dense worst coordinate references
(which can be nonboundary), one valid-zero node; deduplicate to
183 selected nodes. No full grid rerun, no extrapolation into
source-invalid zero padding. Tags and coordinates retained as
derived evidence only, not author LUT coefficient vectors.

All 183 resolve with32 subdivisions, max enclosure width
.000101873V, independent voltage difference1.137e−13V. For all
three metrics (opposite positive, opposite absolute, all-line
absolute), continuous >290V and >290.001V 94/183, at/below89,
zero undecided; sampling at50 angles fails to reveal the continuous
overage in46 opposite positive/absolute and2 all-line cases
(actual threshold 290V). Note equal counts do not mean equal
voltage peaks: 75 cases all-line lower > opposite absolute upper,
max separation3.008808V at7.8Nm,125.6Hz. Largest selected bound
312.180015–312.180115V at17.8Nm,81.2Hz, original source50 opposite
289.999988V, source50 all-line309.865723V, independent3600
312.179933V. This node was a prior source50 all-line worst and
is not asserted representative of the full map. Distinguish discrete
author optimization constraint from independently evaluated exact
continuous static constraint. No fit, no author code execution,
no original publication or hardware acceptance.

## Run

Use absolute, canonical paths in a trusted nonconcurrent local
workspace. Exact source and prior authenticated before decoding;
new result in a separate directory, exclusive stage, short write
guard/fsync, no-replace link and cleanup. Verify-only exact
replay, not hostile concurrent or power-loss proof. NumPy baseline;
optional SciPy for actual MATLAB data (no author code execution).

```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.yepes_continuous_voltage \
 --source /authorized/yepes --prior /local/prior.json --output /private/fresh.json
# Add --verify-only for exact aggregate replay.
OEAL_YEPES_VOLTAGE_SOURCE=/authorized/yepes \
 OEAL_YEPES_VOLTAGE_PRIOR=/local/prior.json OEAL_YEPES_VOLTAGE_RESULT=/private/fresh.json \
 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m unittest tests.test_yepes_continuous_voltage
```
