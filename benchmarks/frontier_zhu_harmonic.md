# Zhu 2026 harmonic compensation: bounded electrical replay

Mingxiang Zhu, Zhizhen Li, Hongyan Sun, Yu Wang, Jue Wang, Hongjun Ni,
*Composite Disturbance Rejection Control for PMSM Drives Based on MFPCC-ESO
and a Normalized Variable-Step ADALINE*, Energies 19(23), 5925,
4 December 2026, https://doi.org/10.3390/en19235925.
Publisher VOR HTML https://www.mdpi.com/1996-1073/19/23/5925, exact
PDF binary and author experiment samples have not been verified. The
following is our equation-level technical transcription, not publisher
text. Formula numbering identifies the VOR HTML. Units are normalized
by the named SI scale in the scalar compiler adapter; model ports are
converted back to physical units by the benchmark host.

## Controller equation anchors

Eq10 (forward Euler ESO, old-state error and preceding voltage):
e = ih - i; ih_new = ih + Ts*(F + alpha*u_prior) - 2*omega0*Ts*e;
F_new = F - omega0^2*Ts*e. Distinguish preceding base voltage,
preceding combined voltage and actually held stationary voltage reprojected
to dq at the observation epoch. All three are explicit hypotheses.

Eq13 (predictive reference): base = (i_ref - ih_new)/(alpha*Ts) -
F_new/alpha. Computation at k applies in interval [k+1,k+2); reference
is constant in this fixed-speed fixture, not a speed-loop replay.

Eq15-17 (decomposer): X=[1,c,s], Y=[c,s], c=cos(6*theta_e),
s=sin(6*theta_e). h6 = W1*c + W2*s; estimate = W0 + h6;
old weights used for outputs. Both d and q channels use same basis.

Eq19 (compensator): comp = V0*c + V1*s; total voltage = base + comp.
Baseline disables compensation but still tracks the decomposer.

Eq21-23 (normalized steps and weights): hsq=h6d^2+h6q^2;
f=hsq/(hsq+gamma); mu=(f+1e-5)/(2+eps);
eta=(0.5*f+1e-5)/(1+eps). W_next=W + mu*(i-estimate)*X;
V_next=V - eta*h6*Y. Compensator disabled baseline freezes V;
intentional wrong-sign branch reverses feedback. Simultaneous old-state
weights; paper indexing wording permits epoch ambiguity. The fixed
normalizations 2 and 1 follow basis energies. Scheduling is not a global
stability proof of the coupled electrical loop.

## Fixed verification fixture

Reference archive reproduced 15 combinations at 50/100/250 rpm,
baseline/base_prior/total_prior/total_reproject/wrong_sign.
Ts=100us, alpha=197, omega0=92 rad/s, epsilon=1e-6, gamma=0.01 A^2;
R=1.6 ohm, Ld=Lq=5.075 mH, pole pairs=4, psi=0.0825 Wb, DC bus=310 V.
Fixed torque reference 0.64 Nm gives iq=.64/(1.5*p*psi), id=0.
The inertia placeholder 0.001 kg m^2 is unused in the fixed-speed
electrical projection. Initial old-state ESO/current/voltage equilibrium;
decomposer q DC weight starts at reference, other weights zero.
Historical synthetic disturbance at interval start is
(1*c + j*0.2*s)*exp(j*theta_e) V in stationary frame, held for one sample.
It is not the actual author VSI dead-time Eq4 waveform, and 2us author
dead time is not executed. Delayed old command is held in stationary
coordinates. Stop before plant response on |u|>Vdc/sqrt(3), |i|>8 A,
or nonfinite voltage. Do not clamp, substitute or omit failed runs.

Source archive identity: OEAL-frontier-zhu-adaline-root.zip SHA256
2e732960619eb091af4ce7e6f54d8bbc1b54609f20c270b03a92b4b224dae9d1;
historical summary b8e5de343e00e2f131feff4629462f430c3815ea583b65289b4a41a1f6dbebe8;
trace e7e78e9e0784a7736707c3a8d25bc5221f70d2edce4995032441d1633633a511.
Old native source 0d39f65, current reference checkout
16ee3aed32eced3660cf187d3bc334fd26417e4d; relevant native files unchanged.
Historical 51,396 accepted ticks, 9 completed trajectories and 6 guard
stops. The two total-voltage ESO branches improve last-window RMS
at 250 rpm and worsen it at both lower speeds. Not author waveform match.

## Replay

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_zhu_harmonic --out /existing/parent/newdir
PYTHONPATH=src:. python -m benchmarks.frontier_zhu_harmonic --out /existing/parent/newdir --verify-only
```

Add `--trace` consistently to both invocations if a per-tick trace is
needed. A normal run publishes an atomic output directory with result
and receipt; verify-only recomputes and compares bytes. Input/output
paths and interpreter must be trusted. Source identity is the local
transcription; the paper claims 1.1 -> 0.2 A at 250 rpm and lower-speed
ordering, but this synthetic fixture is not that experimental setup.
No full author switching, speed-loop, original numerical waveform,
physical deployment, scientific or independent hardware acceptance.
