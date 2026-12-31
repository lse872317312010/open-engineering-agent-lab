# Yan et al. MTPA fit: conditional differential-flux admissibility

DOI 10.3390/electronics13040699, exact CC BY 4.0 publisher VOR 17 pages,
2,373,937 bytes SHA bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b.
Section 2.2 Eq6/7 obtains Lq from steady voltage at id=0 and fixed iq;
this supplies a secant-flux condition under the source model and assumptions,
not a measured differential matrix. Section 3.1 Eq14/15 fits effective PM
and Lq, assumes small variation with id, and derives a static torque law.
Eq1 uses Lq in its dynamic term, not a general differential-flux Jacobian.
Do not conclude source mathematical error: these are effective approximations,
not claimed full nonlinear reciprocal maps.

Conditional positive-q, amplitude-invariant dq coordinates with source rated
12/4A treated as peak caps only; nameplate convention unknown. Use previously
reviewed two coefficient sets with identified Ld, Motor1 identified R=.84Ω
and Motor2 nominal R=6Ω (not independently determined). At id=0, iq=2/10A
(Motor1) or 2/3.5A (Motor2), treat λd=Ld id+D iq+E and λq=iq f(iq).
Differentiating gives Lqq=3A iq²+2B iq+C, and ∂λd/∂iq=D ≠ ∂λq/∂id=0.
The illustrative reciprocal completion λq=iq f(iq)+D id retains all id=0
flux and static torque, but changes torque off-axis by −(3p/2)D id².
At id=−.5A this equals +.00932625/.008438625 Nm for the two motors.
No fit, new inferred physical map, original MTPA locus or optimizer claim.
Wrong-sign completion −D id doubles the mixed curl.

For each anchor integrate 1.5∮λ·di around a .5A by .5A CCW rectangle,
using exact cubic-edge Simpson quadrature and independent constant-curl
identity. This is a conditional coenergy circulation, not measured joules
lost or produced. Literal circulation .00310875/.002812875J, wrong-sign
double, reciprocal zero to numerical error. Existing LocalFluxModel rejects
literal and wrong-sign matrices, accepts reciprocal positive local matrix.
No global or angle-dependent conservation proof.

Use 100µs source sampling duration, actual initialization id=0 at each
anchor, zero and nameplate speeds (800/400rpm, not actual original experiment),
+1V orthogonal perturbation about calculated ideal equilibrium. Source bus
200/100V, ideal circular Vdc/√3 guard rejects two Motor1 iq=10A,800rpm probes.
Every admitted condition has three 4-substep holds: native frozen PMSM,
conditional reciprocal affine LocalFluxModel with existing RK4, and rejected
literal differential law as numerical comparator only. No solver addition,
no inverter or feedback controller; fixed speed imposed, no load dynamics.
Independent scalar inverse and affine Taylor flow verify to <4.55e−14A.
At standstill Motor1 iq=10A q voltage probe, frozen responds .00280505A q,
literal .00569248A, reciprocal .00668799A with .00210955A d cross-response.
This distinguishes static-fit-dependent dynamic assumptions; no physical
inductance or extrapolation validation. Four anchors, 16 proposed ports,
14 admitted native frozen +14 reciprocal +14 rejected literal diagnostic =
42 local holds with168 RK4 substeps; no prior standstill/source static replay.
Source raw PDF not redistributed, no hardware or original numerical approval.

```sh
PYTHONPATH=src:. python -m benchmarks.mtpa_differential_scope --pdf /exact/source.pdf --output /new/result.json
```
