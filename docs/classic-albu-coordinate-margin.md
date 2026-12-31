# Albu 8.6: conditional coordinate-covariance of damping

This supplements the previously indexed-text scalar mechanical witness,
DOI 10.1177/0278364907073776. There is no exact PDF binary and no new
source access. The existing note records original printed K in N/m, while
the witness conditionally uses Nm/rad; source normalization and Eq55
printed exponent remain unverified. No author correction is asserted.

For x = l θ (arbitrary positive coordinate scale l in m/rad),
work-conjugate force is torque/l. In this conditional rotary-to-linear
change, inertia, stiffness and damping coefficients transform by 1/l²;
the same two velocity coordinates transform by l. For Eq54's
quadratic in (motor velocity, relative velocity),
Q=[[Dθ,−(D−Ds)/2],[−(D−Ds)/2,D]] and the physical dissipation is
invariant. Completing the square gives D−(D−Ds)²/(4Dθ), independently
computed by det(Q)/Dθ. The indexed Eq55 multiplier alternative is
D−(D−Ds)²Dθ/4. If the symbols are unnormalized physical coefficients,
the latter mixes units and transforms two terms differently
(1/l² vs 1/l⁶). The hypothetical result does not establish the author's
normalization or actual exponent.

For the three exact prior gain tuples and five arbitrary positive scales,
the derived Schur margin transforms by 1/l², determinant by 1/l⁴,
and power stays unchanged for the same rotary velocity witness. The
literal multiplier numerical admission changes sign for gain tuple one
between l=10 and 100 while the same physical quadratic remains positive.
No real lever is estimated; no measured or full native replay,
original Fig4 reproduction, or hardware acceptance.

Run:
`PYTHONPATH=src:. python -m benchmarks.classic_albu_coordinate_margin`
