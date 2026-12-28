# Kahsay · Two-mass PI with torque feedback

A. H. Kahsay, P. Derugo, K. Szabat & S. Katsura, [Energies 18 (2025), 1914](https://www.mdpi.com/1996-1073/18/8/1914)
([10.3390/en18081914](https://doi.org/10.3390/en18081914), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
Derived equations, checks and plot readings below. No author sample histories were available.

## Binding and cases

Eq. 1 uses seconds and per-unit speeds and torques. Its three equations are
`T1 ω1' = me − ms`, `T2 ω2' = ms − mL`, `Tc ms' = ω1 − ω2`.
Table 6 and §§4–5 give T1 = 0.203 s, Tc = 0.0026 s, T2 = 0.285, 0.570, 0.855 s.
For reporting bases Ω = 1 rad/s and M = 1 N·m, the OEAL one-to-one joint has
J1,2 = T1,2 M/Ω and K = M/(Ω Tc). Thus ms = K(θ1 − θ2)/M and a positive
load opposes rotation. The SI trace numbers are numerically equal to p.u.
values on these **artificial** bases. No physical speed or torque rating
is inferred from the machine powers. Use OEAL's native `joint_terms`,
`joint_rhs` and `rk4`. No friction, damping, backlash, gearing losses,
electrical dynamics or torque limit. §2 assumes an ideal inner loop.

Start all states at zero. Apply a bare 0.5 p.u. speed step at t = 0 and
0 → 0.65 p.u. load at t = 1.5 s, through 3 s (§4, Figs. 9–10). The step
shape and zero initialization are explicit replay hypotheses. Use Table 6's
0.5 ms as integration and recording interval. The paper does not specify
the simulation integrator. Plant, PI and any observer evolve together at every
RK stage. Inputs are right-continuous and fixed across all four stages of an
interval. Each row has current states and algebraic outputs, including the endpoint.

Fig. 3 gives `e = ref − ω1`, `I' = ki e`, `me = kp e + I − k1 m − k4 d`,
where I and m are p.u. torques and d is in p.u./s. kp, k1 are normalized,
ki is in 1/s and k4 in s. Store k4 d as torque to retain OEAL stream units.
For the following cases, the derivative signal can be recovered by dividing
that column by the recorded, nonzero k4.

* `f7_exact` uses Table 5's selected gains (21.9292, 121.84, −0.0481, −0.0010)
  and perfect state feedback m = ms, d = ms'. This isolates those gains.
  It isolates a different feedback path from the observer and the pole comparator.
* `f5_exact` and `f9_exact` substitute the other Table 5 rows, respectively
  (22.0623, 124.0488, −0.0380, −0.0019) and (21.2853, 121.84, −0.0394, −0.0023).
  These are gain sensitivity cases only. The §4 figure readings apply solely
  to the two f7 hypotheses.
* `companion_dob` uses the same gains with a **conditional** observer.
  With v = ω1 − h, integrate T1 h' = me − m + q1 v, m' = d + q2 v,
  d' = q3 v. Eqs. 6–8 give q1 = T1(2a+1)p, q2 = −T1(2a+1)p²,
  q3 = −T1 p³. Only me and ω1 are sensed. The me injection here follows
  Eq. 1. [Fig. 4](https://mdpi-res.com/energies/energies-18-01914/article_deploy/html/images/energies-18-01914-g004.png)
  instead adds me to m', mixing torque and torque rate. At the loaded
  equilibrium m = ms = me = 0.65 and d = v = 0, its printed path yields
  h' = −0.65/T1 and a numerical m' of 0.65. Retain this failed check.
* `companion_pole` uses perfect feedback and Eqs. 2–5, **retuned** per T2.
  The target paper omits numerical ξ, ω, a and p. Only for the two companion
  sensitivity cases use ξ = 1, ω = 30/s, a = 1 and p = 90/s from the
  same authors' [related study, pp. 114–115, Fig. 6](https://www.red.pe.org.pl/articles/2025/6/19.pdf#page=3)
  ([10.15199/48.2025.06.19](https://doi.org/10.15199/48.2025.06.19)).
  The observer polynomial also follows the target's [ref. 63, Eqs. 19–20](https://www.mdpi.com/1996-1073/17/19/4786).
  These sensitivity cases do not identify the authors' settings.

## Checks and limits

Use SciPy's matrix exponential only as an independent reference in reduced
coordinates (ω1, ω2, ms, I, constant inputs and optionally v, m, d).
T1 v' = m − ms − q1 v eliminates me. Require absolute errors below 1e−5
in the recorded speeds and torques, including k4 d, and a first-halving
error ratio below 0.15 on nominal observer feedback. Check polynomial
coefficients against (s + 30)⁴ and (s + 90)³ at relative tolerance 1e−10.
Reversing load polarity must change the nominal speed by more than 0.05 p.u.
Eq. 25 MAEs use all 6001 rows in Table 2–4 column order. The companion
comparison is diagnostic. No gain fitting or BiOA optimization is performed.
Table 1 omits search bounds and the exact objective input histories are unavailable.
The §3.3 optimization values of T2 are distinct from the §4 test values.

Read extrema for 1× (blue), 2× (black) and 3× (red) T2 from the publisher's
[Fig. 9](https://mdpi-res.com/energies/energies-18-01914/article_deploy/html/images/energies-18-01914-g009.png)
and [Fig. 10](https://mdpi-res.com/energies/energies-18-01914/article_deploy/html/images/energies-18-01914-g010.png).
Origin is upper left, zero based. In each half-open crop in `PIXELS` find
the lowest speed or highest torque pixel of each color. For blue require
B > 130 with B − max(R,G) > 90. Swap red and blue for red. For black require
max(R,G,B) < 65. Allow ±2 px for
trace thickness and calibration. Speed at y = 608.5 and 390 is 0 and 0.5 p.u.
Torque at y = 608.5 and 381.5 is 0 and 2.5 p.u. respectively. This
approximate visual comparison cannot substitute for the original data.

| Panel and quantity | [x0,x1) × [y0,y1) | 1× (x,y) | 2× (x,y) | 3× (x,y) |
|---|---|---|---|---|
| 9c loaded motor minimum | [222,243) × [391,410) | (230,406) | (233,403) | (236,402) |
| 9d loaded output minimum | [695,709) × [390,421) | (700,419) | (702,411) | (705,408) |
| 10c starting motor torque peak | [75,95) × [381,518) | (79,494) | (82,438) | (84,390) |
| 10c loaded motor torque peak | [220,249) × [480,560) | (229,517) | (233,523) | (237,525) |
| 10d starting shaft torque peak | [548,564) × [381,548) | (552,524) | (555,467) | (558,419) |
| 10d loaded shaft torque peak | [695,721) × [480,560) | (702,518) | (706,525) | (710,527) |

`check_renders(fig9, fig10)` verifies these coordinates against uint8
RGB(A) NumPy arrays. SHA-256 of the web tool's PNG renders used here,
which may differ from other renditions of the same figures, in figure order:

```text
864×1000  3ecff6752925b9cf5845707804f7092c2b03ea941780589f13b083792ba96e9a
859×1000  d269e2db2f9ad43b8c93c539a91b4f0f8581f1a8b41c533d8006e19b182e2d2e
```

Both f7 variants fall within the reading bands for all 12 loaded extrema
and outside them for all six starting torque peaks. Thus loaded extrema
also fail to distinguish these two hypotheses.
The unshaped step gives kp × 0.5 = 10.9646 p.u. at startup, beyond even
the 2.5 p.u. upper axis of Fig. 10c. Resolving the reference trajectory,
torque path, estimator wiring and gains requires additional source evidence.
Agreement after loading alone cannot establish waveform or performance replication.
