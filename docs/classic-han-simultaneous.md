# Han Eq26 simultaneous command/observer algebraic closure

DOI 10.1109/TIE.2008.2011621. Institutional MESA Lab exact paper listing
[local PDF](https://mechatronics.ucmerced.edu/adrc), p903 Eq26 visibly
checked on official web PDF, no local binary available or reverified.
Previous exact PDF SHA998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51
is historical identity only. Prior Eq11 two-scale TD evidence and full
nonlinear explicit listed/old-state predict16 cases remain unchanged,
including independent full-loop mismatch of dimensional listed b0=.5
and raw feedback saturation branch stopped at2.412s. No source author
numerical trajectory or authoritative update ordering established.

Eq26 uses u in the z2 update, then e2 from updated z2 to produce u.
Earlier two explicit schedules use either previous u in observer or
old states to compute the current command. New hypothesis: freeze old
state and measured y, update TD and z1,z3 from old states; write
z2+(u)=z2+(0)+h*b0*u, e2(u)=v2+−z2+(u). The same-sample scalar command
map F(u)=−(fhan(e1,c*e2(u),r,h1)+z3+)/b0 with e1 independent of u.
For a hypothetical actual actuator limit apply symmetric clip to F,
and use the applied u in the ESO. This solves a scalar algebraic
equation before updating the plant, not evidence which epoch author
implemented; not implicit integration of future measured output.

Piecewise derivative proof: define a0=h1*v, y=x+a0. In inner interval
a=a0+y, derivative wrt v exactly 2h1. Outside a=a0+sign(y)*
(sqrt(d²+8d|y|)−d)/2, derivative wrt v=h1*(1+2d/sqrt(d²+8d|y|)),
in [h1,5h1/3] since |y|>=d. At y=±d the two expressions coincide.
fhan=−r*clip(a/d,−1,1), continuous also at a=±d, nonincreasing in
v and Lipschitz <=2r*h1/d. Hence F is continuous nonincreasing in u,
slope magnitude <=2*c*h*r*h1/d (b0 positive cancels); clipping keeps
it nonexpansive. At h=.002,h1=.008,r=20,c=1, bound .0002 for printed
d=h1*r², .5 for dimensional hypothesis d=h1²*r. No universal
contraction/stability for all controller parameters. Bounds verified
by 20 local boundary-crossing secants per variant and alternate
piecewise algebra, not a numerical substitute for the analytical
continuity. Since |fhan|<=r and z3+ independent of u, a finite bracket
|u|<=(r+|z3+|)/b0 (or min with limit) contains unique root of u−F(u)=0.
Independent fixed-point iteration and bisection check the same state;
the solve itself does not use a future measurement.

Nominal prior normalized Eq19 plant xdot=v, vdot=u+F(t), same
disturbance/reference and zero initial states, h=.002, r0=r=20, c=1,
h1=4h,b0=b=1. No gain sweep. Three new implicit trajectories: printed
and dimensional with unlimited command, dimensional with hypothetical
±2 applied feedback. 12,000 ticks/12,003 native RK4 segments including
source disturbance sign events; independent exact held constant
acceleration, plus separately evolved independent fixed-point closure.
For identical old states compare explicit listed and predict command
only, no prior explicit trajectories rerun. All three complete8s;
raw reference RMS .846445517/.147778711/1.314270308, final-second
.708310515/~6.45e-17/.191579421. Printed TD endpoint0.220348, plant
0.524916; dimensional unclipped both1.0. Contraction of instantaneous
scalar equation does not establish trajectory tracking stability.
Same-input plant parity <=2.56e-13, independent same-state command
parity <=2.32e-12, fixed-point residual <=2.78e-14, separately evolved
position/speed errors <=6.52e-13 and applied command <=5.07e-10.
At ±2, 3896 clipped ticks, raw peak21; substituting raw rather than
applied u into the observer at those same states changes z2 by up to
.038, analytically h*b0*(raw−applied). This is a local negative
comparison, not a new raw-feedback trajectory or source saturation
policy. Prior failures remain and no source d correction or actual
author clock claim.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_han_simultaneous
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests -p test_classic_han_simultaneous.py -v
```
Fresh operator-controlled stdout only. No source images or full trace,
original experiment or hardware acceptance.
