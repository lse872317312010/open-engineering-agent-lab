# Zhu 2021 review — conditional observation contracts, not controller

Existing fixed24 DOI 10.1109/ACCESS.2021.3072959, IEEE Access 9,
59059–59084, CC BY4.0. Exact [institutional indexed published copy](https://eprints.whiterose.ac.uk/id/eprint/173931/1/09402773.pdf)
and the previously reviewed technical transcription `examples/paper/cd_zhu.md`
(§III, Eq14 reference versus terminal voltage) support the underlying
equations, not the hypothetical nuisance models used here. This gate
does not newly verify PDF bytes, original plots or source raw records.
Source Eq10 torque and Eq11 mechanical balance are structural context.
The existing cd_zhu/cd3_zhu fixed radial-drop rank, resolution and native
transfer results remain separate and are not rerun.

At steady state, known exact dq currents and electrical speed, constant
rotary PMSM parameters p=(R,Ld,Lq,psi) shared across all four new
conditional points (id,iq,w)=(0,2,200),(3,4,600),(-3,4,400),(4,-3,-300)
in A,A,rad/s, no unmodeled cross-saturation, dynamic current derivatives,
angle error or unknown motor pole count. These designed points are not
author measurements. The motor voltage rows are
[id,0,-w iq,0] and [iq,w id,0,w]. Measured/requested observation
model is y=A p+N n; the nuisance n is independently free at each point
under the stated conditional contract. Eq10 torque row with four known
pole pairs is [0,6 id iq,-6 id iq,6 iq]. If mechanical load torque is
unobserved, even exact steady speed with known friction does not create
an independent torque measurement: the unknown load enters the balance.
The explicit example chooses zero known friction, zero acceleration and
signed load equal to modeled electromagnetic torque.

Exact integer/rational elimination gives motor rank rank([A,N])-rank(N).
Independent numerical projection of parameter-scaled columns away from
nuisance columns agrees. The mixed voltage/torque singular values are
numerical rank witnesses only, not a unit-invariant condition number
or practical noise bound. No identifiability claim for actual hardware.

| Observation contract | rank | conditional unobservable directions |
|---|---:|---|
| both terminal dq voltages known | 4 | none in these exact points |
| only d terminal known, arbitrary q voltage error | 2 | Ld, psi |
| request only, independent radial scalar along current per point | 3 | R |
| request only, independent arbitrary dq voltage error per point | 0 | all four |
| arbitrary dq error, independently measured electromagnetic torque | 2 | R, common Ld/Lq shift |
| arbitrary dq error, only speed balance with independent unknown load | 0 | all four |

The arbitrary radial nuisance is deliberately **different** from the old
one common radial drop: with the independent amplitude varying per point,
multiple current rings cannot resolve R. Counterexample R=.2→.25Ω,
same remaining parameters, initial all .4V radial amplitudes become
.3/.15/.15/.15V (positive) and leave all request observations equal.
For independent measured torque, add .05Ω and .1mH to both inductances;
torque is exactly unchanged because only Ld−Lq and psi appear. Arbitrary
dq errors absorb the changed voltage. In the unknown-load alternative
the load is allowed to change independently and absorbs changed torque
while speed balance remains zero. Every alternate parameter vector stays
positive; five explicit reassignments preserve the assumed observations
to floating precision. These are structural null families, not evidence
that actual VSI errors are arbitrary/radial, parameter choices are real,
or direct torque sensing is present. A torque computed from the same
unknown model is not an independent measurement.

No new native/controller/hardware replay, fit, author experiment or
verification promotion. The original review has no single controller
to reproduce.

```sh
PYTHONPATH=src:. python -m benchmarks.zhu_observed_ports --output /private/fresh.json
# same arguments plus --verify-only validates exact existing bytes
PYTHONPATH=src:. python -m unittest discover -s tests -p test_zhu_observed_ports.py
```
