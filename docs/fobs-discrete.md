# FOBS vs same-pole DOB: check the torque epoch first

This is an estimator-only reconstruction of the mechanical update in
[Dursun and Ozcira Ozkilic, *Energies* (2025), §§3.2 and 4](https://doi.org/10.3390/en18040883),
under the [frozen replay contract](fobs-discrete-contract.md). It is not a
reproduction of the paper's hardware or its speed and position performance.
For d measured in N·m, the speed-row load entry is `-h/J` (not `-h` in Eq. 10).
The reconstruction uses one prediction and one innovation injection, not
the extra state multiplication printed in Eq. 12; its posterior matrix is
`(I - K C) A` and its measurement input is `K y[k]`. The printed Eq. 13 is
not used as executable code.

## What is and is not equivalent

Let `a = 1 - h B/J`, with torque `u[k-1]` covering the preceding interval.
For the posterior load output, zero perturbation histories, and identical
uniform, unwrapped observations:

```text
D(z) = det(z I - (I - K C) A)
     = (z-1)[(z-a)(z-1+Ktheta) + z h Komega] - z Kd h^2/J
Q(z) = -Kd h^2/J * z / D(z)
Dhat = Q(z) [ U(z) - (J/h^2) (z-a)(z-1) Y(z) ]
```

The position inverse by itself is not causal. Together with Q the output
is causal. The scalar implementation applies the angle difference at k
but takes the torque at **k−2**: in explicit Euler, torque first alters
speed, then that speed alters position the next tick. That extra sample
belongs to the observation of angle, not the compute time of a controller.
The high-order scalar recurrence is a test oracle, not proposed firmware.

The test independently solves the three-state frequency-domain response
with NumPy at six frequencies, across three model clocks/damping fixtures.
The sample replay's **10,000 points** differ by about **2.31e−13 N·m**; moving
only the torque term one tick earlier makes the error **1.39 mN·m**. These
are synthetic double-precision results. A one-pole DOB applied to separately
estimated velocity, wrapped/asynchronous encoder input, and the FOBS
angle/speed outputs are outside this equivalence.

## Saturation witness: clean angle residual, false load

For requested +0.12 N·m, nominal cap +0.08 N·m, and no external load:

| Torque supplied to the estimator | Steady false load | Peak absolute estimate |
|---|---:|---:|
| Unlimited request | +40.0 mN·m | 40.62 mN·m |
| Limited request | ≈0 | 3.20 mN·m |
| Achieved end sample assigned to the previous interval | ≈0 | 0.477 mN·m |
| Ideal achieved mean over the completed interval | 0 | 0 |
| Same completed-interval mean with a +10% torque-scale error | +8.0 mN·m | 8.11 mN·m |

The unlimited-request angle innovation falls below 1e−8 rad after settling;
it cannot certify a correct physical load estimate. Two plants with
identical command and position traces are included: one has a torque
shortfall and no load, the other has no shortfall and a resisting load
equal to that first shortfall. Command-only estimates coincide, and only
the ideal achieved-torque inputs allow the witnesses to diverge. Neither
estimator observes the injected load directly or receives future torque.
In hardware an estimate of applied torque also needs time alignment and a
calibrated current-to-torque model; the synthetic interval mean is an
information control, not a ready-made field measurement.

This is separate from the [impedance interaction study](https://github.com/lse872317312010/open-engineering-agent-lab/pull/113).
A next comparison should use the same torque/encoder timing and pre-match a
noise cost or disturbance bandwidth before comparing FOBS to a torque-aided
two-state observer plus a conventional DOB. Assess estimator accuracy and
closed-loop speed dip/recovery separately.

```sh
python -m unittest discover -s tests -p test_fobs_discrete.py -v
python -m benchmarks.fobs_discrete --output outputs/fobs
```

`matched.csv` and `saturation.csv` preserve the evidence by epoch. The general
CI or a lint result alone does not imply that the gates ran.
