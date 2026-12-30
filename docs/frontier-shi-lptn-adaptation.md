# Shi and Sheng PM machine LPTN online adaptation

DOI [10.3390/en19041031](https://doi.org/10.3390/en19041031), Energies 2026,
19(4), 1031. Exact published 18-page open CC BY
[PDF](https://mdpi-res.com/d_attachment/energies/energies-19-01031/article_deploy/energies-19-01031.pdf)
5,572,430 bytes SHA256
`0cbf68014e92189e431d39d3197d18c4f84ded2b5ca5f7839692c6a3b4e127f1`.
Reviewed Eqs25–41, Table3/4/5 and sections4–5. Original full 39-node
thermal network parameters and raw temperature/loss recordings absent.
Source describes 10 kW, 12-pole, 900 rpm motor; temperature sampling about
1 Hz, adaptation every 3 min; F=0.05 in Eq41, copper α=0.00393/K
relative to 20°C. Source intentionally changes model housing-to-environment
resistance from 9.1 to 6.1 K/W while testing at 600 rpm/70 Nm.
Do not redistribute original PDF or imply reproduction of those trajectories.

```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.frontier_shi_lptn_adaptation \
  --source-pdf "$PDF" --out /tmp/shi-review.json
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.frontier_shi_lptn_adaptation \
  --source-pdf "$PDF" --out /tmp/shi-review.json --verify-only
OEAL_SHI_PDF="$PDF" OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_frontier_shi_lptn_adaptation.py
```

## Native representative thermal model, explicit parameter sensitivity

Existing OEAL thermal_rhs winding/case/board (three states, not source
39-node PMSM topology) with source R perturbation, nominal sample interval,
Eq41 weighting and 20°C copper coefficient. Other thermal coefficients,
losses, ambient and measured-temperature input are explicitly synthetic.
Native explicit Euler per Eq25–28. The propagation of sensitivities in
Eq35–37 checked against central differences for resistance, winding
capacitance and copper loss scale. Six cases: 180/360/720-s histories with
fixed synthetic measured-temperature input vs state-dependent copper
feedback. 2,520 representative native sensitivity steps, not counting
additional finite-difference and optimizer evaluations. Maximum Jacobian
difference 3.072e-9 and relative objective gradient difference 6.785e-10.

For sensor-by-time residual E, Eq33 trace(E W E-transpose) is well-defined
with temporal weight W. The printed Eq34 left multiplication (W'+W)E
does not have conforming dimensions for a non-square E. Transposing Y
to the time-by-sensor orientation of Eq31 allows left temporal weights
but not the printed Eq33 product. The implemented dimension-consistent
row-weighted derivative matches the scalar trace within 1.42e-14.
This is an interpretation of source formulas, not a statement about
author code. Eq38 is treated as variation (the prose describes that);
without adding the baseline it cannot approximate the absolute objective.
If P is held external, Eq35 recursion suffices. If copper loss uses
predicted winding temperature, the state Jacobian needs dP/dT; omitting
it changes the conditional sensitivity by as much as 0.879863. Neither
branch is attributed to undocumented author implementation.

## Source-conditioned synthetic adaptation and retained negative

Source-style weighted objective with separate representative SciPy SLSQP
and at most three iterations per successive available-history update
(180,360,540,720 s), initial R=6.1, synthetic truth R=9.1. The unnormalized
source-style objective reaches 9.1 K/W by 540 s on this deterministic
synthetic trace. Dividing the objective by sample count preserves its
exact optimum but under the same three-iteration cap only reaches
8.67838 K/W at 720 s. Retain actual nonconvergence and optimizer flags,
not an assertion that either reproduces author MATLAB fmincon. No
wall-clock comparison. Source Table5 reported 107 vs 459 seconds and
1.6 vs 7.6°C variation (authors' results only); source later comparison
reports average 2.3°C versus 11.9°C with EKF-tuned parameters.

At exact thermal equilibrium with initial state held and fixed copper
loss input, winding-capacitance sensitivity is ~1.32e-16; a transient
excitation makes it ~0.0430. Static temperature fit does not establish
thermal capacitance identifiability. No source 39-node simulation,
original SQP/EKF or hardware validation claim.
