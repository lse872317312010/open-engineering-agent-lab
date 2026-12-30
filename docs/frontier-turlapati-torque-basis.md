# Turlapati et al. — joint torque compensation basis identifiability

[DOI 10.3390/s24237465](https://doi.org/10.3390/s24237465),
[exact publisher full text](https://www.mdpi.com/1424-8220/24/23/7465)
(2024 Sensors, 24(23), 7465). The institutional dataset/code link in its
Data Availability statement returned a CAPTCHA during public inspection.
No access controls were bypassed; original author files and PDF bytes have
not been acquired. The source typed equation anchor is independently authored.
The [official 11-page CC BY 4.0 PDF](https://mdpi-res.com/d_attachment/sensors/sensors-24-07465/article_deploy/sensors-24-07465.pdf)
was visually inspected online: pp. 5–6 confirm Eq. 8, Eq. 9, Eq. 14 and Eq. 16.
Figure 2(a) also displays the two full complementary sigmoid curves crossing
at 0.5. The direct PDF byte request returned HTTP 403, so no local PDF hash or
source dataset availability is asserted.

## Source-reported measurements and model boundary

The source considers Kinova Gen3 joint 7 with a 30-second alternating torque
command of 1–3 Nm in free rotation and 1 Hz filtering of the displayed
unloaded torque. It reports an identified offset −0.1189 Nm, ripple amplitude
about 0.2 Nm and friction range about −0.3 to +0.1 Nm. In the separate bearing
inspection, published RMS error before and after compensation is 27% and 11%
relative to the external load-cell benchmark. Those figures are paper
reports, not reproduced author measurements or hardware acceptance.
The source's independent no-load and loaded runs are unavailable to us.

Equation 2 decomposes sensed joint torque; the authors simplify to the
single-joint configuration without rigid-body dynamics. Our experiment
examines only the linear-in-parameters intrinsic basis and subtraction.
Two Fourier harmonics and logistic tuning values 1.5, 6 and 100 are synthetic
choices; the source's actual harmonic count, logistic tuning, weighting,
training data, and exact chosen gate implementation are not confirmed.
External sigmoid/trigonometric primitives are explicit outside the native
arithmetic DAG, which evaluates the weighted sum and subtraction. No plant
or servo-loop simulation is claimed.

## Structural null direction

The two printed Eq. 9 logistic basis functions satisfy

```text
p(v) = 1 / (1 + exp(-alpha*v))
n(v) = 1 / (1 + exp(alpha*v))
p(v) + n(v) = 1
```

Under the literal sum in Eq. 16, including Eq. 14 constant offset, the
design matrix necessarily has a nonzero null vector. Perturb the positive
and negative Coulomb coefficients by the same constant c and the offset by
−c. This leaves the predicted intrinsic torque unchanged for every state
and every positive alpha. No richer excitation alone removes this
particular structural relation. Eq. 5's stated full-column-rank assumption
cannot hold for those literal columns together; its normal-equation inverse
would not be well defined. Least squares can still predict net torque using
a gauge, a pseudoinverse, or an independently calibrated offset. A unique
physical decomposition is not available from literal summed-regression data
alone. This is a conditional reading of the printed equations, not a claim
that the authors used that literal rank-deficient implementation.

Eq. 8 instead describes gating by velocity sign with zero Coulomb torque
at zero speed. Applying this gate to the logistic columns creates a different
model. Our conditional basis comparison finds full rank on alternating
synthetic motion for the gated formulation, but only rank five for constant
positive speed. Both interpretations are retained; neither is substituted
for the undocumented actual author implementation.

## Native and independent calculation

The benchmark computes 18 rank cases (3 state families x 3 alphas x 2
interpretations). Literal rank is five of nine on constant positive speed
and eight of nine on the alternating families. The independently gated
variant attains nine on the latter two families. Numerical rank is a
synthetic-data property; the literal analytical null is exact.
NumPy SVD is used for rank and least squares, not for a physical plant.

On a different synthetic holdout trajectory, 6,002 native sum/subtraction
evaluations compare two gauge-equivalent fits. Shifting offset by 0.7 Nm
changes prediction by only floating-point error. A constant 0.15 Nm load
deliberately included in nominally no-load training is then erased from a
test measurement; this is a confounding counterexample, not an author
experiment. At zero speed the illustrative unequal Coulomb weights yield
−0.1 Nm for the literal smooth sum versus zero for the gated formulation,
another retained source-interpretation distinction.

## Offline replay

```bash
PYTHONPATH=src:. python -m benchmarks.frontier_turlapati_torque_basis --out /private/new.json
PYTHONPATH=src:. python -m benchmarks.frontier_turlapati_torque_basis --out /private/new.json --verify-only
PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_frontier_turlapati_torque_basis.py'
```

Result is a synthetic aggregate only. Local reference result SHA-256
`9aaa05f041a49690b081c8c8f20b1d143b85c68677cffc9f00d98ea7cafc02c4`
(the exact floating SVD results may be platform-specific; the rank and
analytical null tests do not require bitwise equality across numerical
libraries). No original numerical experiment, closed-loop reproduction,
or independent hardware acceptance.
