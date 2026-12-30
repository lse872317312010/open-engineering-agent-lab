# SCARA 550 · reviewed numerical transcription

Giovanni Boschetti and Teresa Sinico (2025), *Dynamic Modeling and Parameter
Identification of a SCARA Robot Including Nonlinear Friction and Ball Screw
Spline Coupling*, J. Intell. Robot. Syst. 111, 96.
[DOI 10.1007/s10846-025-02303-7](https://doi.org/10.1007/s10846-025-02303-7)
· [publisher PDF](https://link.springer.com/content/pdf/10.1007/s10846-025-02303-7.pdf)
· [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) per p. 26.
Changes include transcription, notation, SI conversion, pixel readings and independent
checks. The paper's archive has separate, unconfirmed terms. No archive data used.

## Mechanism and port boundary

p. 8 Tables 1, 2 and Fig. 2. Axis 3 travels down, q3 in mm, q4 rotary.
Use metres and radians below. Motor constants in Nm/A, reduction magnitudes,
rotor entries interpreted as kg m² for the inertia check only (header prints kg/m²).

K = 0.54 0.42 0.37 0.37
N = 80 50 1.5 50
J = 0.000037 0.000017 0.0000063 0.0000063
Geometry = 0.300 0.250 0.020

Lead h = pitch/(2π) in m/rad from p. 10 Eq. 42. Reduced axial speed u = dz/dt / h, effort L = h F, spin speed r = dθ/dt, effort T. Downward F is positive.
Printed p. 9 Eqs. 38–39 give [z,θ] = [[h,h],[0,1]] diag(n3,n4) [m3,m4]. Differentiate with motor speeds w, take b3=n3, b4=n4, a=b3 w3, r=b4 w4, u=a+r.
Reciprocal engineering candidate from Eq. 42 and Table 2 uses b3=1/n3 and b4=1/n4. Eq. 42 constrains b3 only. Then a=b3 w3, r=b4 w4, u=a+r.
Virtual work derivation for either map gives L u + T r = t3 w3 + t4 w4, t3=b3 L and t4=b4 (L+T). The ideal transform excludes friction and empirical offsets.
Drive p. 8 Table 2 and Sec. 4.1 give t=K i, hence i=t/K in A. No controller or current limits inferred.
Clock pp. 8–9. PLC reports every 1 ms. A reported 5 kHz zero-phase Butterworth cutoff exceeds the corresponding 500 Hz Nyquist frequency. No substitute filter.

## Holding torque and payload

p. 10 Eqs. 41–42 and p. 11 Eq. 43 give the unloaded motor torque, reflected
force, g0 and mass. p. 12 Eqs. 46–47 give measured offset magnitudes on motor
3 at successive mass additions. p. 14 reports signed motor 4 increments.
Numbers are retained even when they disagree.

Gravity = -0.0255 -12.0166 9.80665 1.2254
Payload = 0 2.24 3.32
Steps3 = 0.0562 0.0275
Steps4 = -0.0088 0.0042
Offsets = 0.8237 0.0039

Eq48 p. 14 holds t3m = -0.0255 - mp g0 h/(n3 η3). Eq. 49 holds t4m = -k4 mp. The empirical offsets are separate from ideal work. Compare only differences between payload curves in Fig. 8.

## Angular friction

pp. 11–16 Figs. 7–8, Eqs. 44–45 and Tables 3, 6 and 7. Each row is in increasing
φ order. The table curve has Nm units and v is the reported angular coordinate
in rad/s. A speed in m/s cannot be used here. In particular, the identification
coordinate for axis 3 during simultaneous spin is unresolved. Dividing curve
torque by N is a testable plotting convention, separate from the dual map.

Eq44 p. 12 sums φ1 [σ(φ2(v+φ3))−σ(φ2 φ3)], φ4 v + φ5 sign(v) v² + φ6 v³, and (φ7−φ1/2) sign(v) exp(−(|v|/φ8)^φ9). Here σ(x)=1/(1+exp(−x)), sign(0)=0.
Eq45 p. 12 uses Eq. 44 at |v|≤φ12, else sign(v) [φ10+φ11 (|v|−φ12)]. No blending, smoothing, saturation or continuity correction.

T3.1 = 20.2081 6310 0 36.4859 -12.1858 2.2721 10.7521 0.0035 2 59.688 16.547 2.4435
T3.2 = 7.7121 5160 0 5.0421 -1.1949 0.1834 4.205 0.0017 3 12.285 2.4867 2.6181
T3.3 = 0.2614 570 0 0.0118 -0.000955 0 0.1445 0.0349 2 0.1653 0.00387 4.3633
T3.4 = 3.475 6870 0 1.2778 -0.1124 0.00261 2.5051 0.0105 1 6.0712 0.1106 6.9813

Table 7 optimized values give only φ1…φ9. Restrict to Eq. 44 diagnostics.

T7.1 = 18.7841 1890 0 40.8739 -16.9275 3.3487 8.688 0.0059 3.4
T7.2 = 6.775 1550 0 5.3388 -1.1452 0.1219 3.1421 0.0003 5
T7.3 = 0.2376 272.9578 0 0.0098 -0.000916 0 0.1207 0.0014 3
T7.4 = 3.6915 4120 0 1.6643 -0.1518 0.00366 1.5002 0.0147 1.4

pp. 24–25 discuss repeating identification after temperature or lubrication
changes. No temperature coefficient, reference temperature or thermal law is
provided. Table 6 and Table 7 use different m3 values (1.2254 and 1.7533 kg).

## Appendix checks

p. 25 Eqs. A11–A16, A18, A20, A25–A27. For each table select the eight
coefficients in A20 order. A15 adds Im3,eq to a linear mass despite the
numerical correspondence to J3 n3². Numeric consistency checks only.

A6 = 2.4982 1.6079 0.4291 0.0425 1.2254 0.000014 0.1401 0.0158
A7 = 2.6001 1.6511 0.4298 0.0425 1.7533 0.000014 0.1531 0.0158

A13 gives −J4,zz coupling to q4. A26 prints equal Y17,Y27,Y47 = ddq1+ddq2−ddq4.
A18 prints dq1 a1 sin(q2)(a2 m3 + c2x m2) whereas A27 and A29 use dq1².
A25 prints only the trigonometric terms for Y15. At q2=π/2, unit ddq1 and
zero velocity, A11 still contains m3 (a1²+a2²). No complete regressor assumed.

## Conditional coupling probes

p. 3 Eq. 2 reflects rotor inertia as J n². p. 6 Eqs. 30–33 put friction on
the required-effort side of the balance, using zero friction at exact rest.
We test two hypotheses with the reciprocal reduction. The third friction
argument is either the ball-nut rate a or the normalized linear rate u=a+r.
For a, the third term contributes b3 f(a) only to motor 3. For u, it
contributes b3 f(u) to motor 3 and b4 f(u) to motor 4 by virtual work.
In each case add b4 f4(r) on motor 4. When r=0, power and motor 3
agree but the stationary motor 4 can still carry a reaction. To choose, measure
that reaction or collect simultaneous two-axis records. Neither includes stick dynamics.

p. 6 Eq. 34 separately adds gravity. p. 25 A30 includes −g0 in Y35.
Applying both unmodified would count the gravitational term twice at rest.
