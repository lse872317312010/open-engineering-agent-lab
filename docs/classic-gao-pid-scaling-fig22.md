# Classic 2.3 Gao ACC 2003, Example 2.1 PID auto-scaling

Exact author PDF *Scaling and bandwidth-parameterization based controller
tuning*, 8 pages, 159,872 bytes, SHA-256
`c0c5c00c4618ad30c16d5a1b217e4089aa1a1176638a82ed44c5e1821b1ee030`.
Existing classic identity, not a new paper. The previous 18 native groups
and 56 PD bandwidth cases concern a later example and stay unchanged.
This supplement examines the explicit source Example 2.1, Fig.2.2
unit-step **simulation**, and printed frequency margins, not hardware.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_gao_pid_scaling_fig22 \
 --pdf /absolute/source.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_GAO_BANDWIDTH_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_gao_pid_scaling_fig22.py
```

Pillow and Poppler rasterization required only for actual source checks.
Exact PDF and core RK4 verified before actual replay; exclusive staged
output refuses overwrites and symlink output. No original image/raw
waveform is redistributed.

Source plant 1/(s²+s+1), PID (Kp,Ki,Kd)=(3,1,2). Eq2.8 scaling with
unit gain scale and frequency factor 10 gives (3,10,.2) on
1/((s/10)²+s/10+1). The source loop L=(1+3s+2s²)/(s(s²+s+1)).
For x=ω², |L|=1 implies x³−5x²−4x−1=0; one positive root by sign
changes and direct bisection. Im[numerator × conjugate(denominator)]
= −ω(1+2ω⁴), strictly negative for ω>0, so no finite negative-real
crossover, infinite gain margin. Independent results:
ωc=2.3934720865 and 23.9347208651 rad/s; PM=82.3717926684°,
both as printed to reported precision. These are **gain crossover**,
not closed-loop −3dB bandwidth. Analytical continuous loop, no clock or
hardware inference.

Fig.2.2 PDF page 2, 250dpi. Fixed reviewed crop (1100,800)-(2100,2050).
x135..772 represents 0..10s. Selected colored traces, original blue and
scaled dashed green, no graph data reconstruction. Position y535..445
represents 0..1, zoom y570..649 represents 1..0.985, control y774..684
represents 0..3. Selected columns away from legend; envelope local
colored ink ±2 columns, add ±2 rows as a graphical tolerance. Color
thresholds 30 blue, 20 green, reject absent ink; preserve dashed gaps
and compare only time centers. These are NOT measured or statistical
uncertainty intervals, nor joint time/axis uncertainty propagation.
31 selected boxes: 17 original, 14 scaled, three panels. Source
scaled trace inspected only first 1s, original first 10s.

Native continuous RK4 with zero initial position/velocity/integrator,
conditional D-on-measurement vs ideal D-on-error unit-step impulse.
The second includes initial velocity jump ωp²Kd, regular control
thereafter (impulse itself not compared to finite plotted control).
Analytic independent reference uses exact residues with D=s³+3s²+4s+1
and depressed cubic z³+z−1; numerator (3s+1) or (2s²+3s+1) for
measurement-D or reference-kick. Two normalized timestep caps 2ms/1ms
(actual scaled dt cap 0.2/0.1ms); 1000 common normalized checkpoints
and source center times. This clock is not original author sampling.
No source gain, initial state, or curve fit.

* Derivative-on-measurement conditional branch matches 17/17 original
  and 12/14 scaled boxes; retains both scaled failures (zoom at .8006s,
  control at .1570s). Cannot rule out plotting/dash/time resolution
  or alternative author implementation; no author error assertion.
* Derivative-on-reference impulse matches 3/17 and 5/14, distinct
  failure of conditional interpretation despite same loop margins.
* Wrong unscaled PID gains on scaled plant match 0/14, normalized
  position/control max absolute numerical difference 2.08355. Two-grid
  agreement only for this negative branch, no independent analytic
  reference for it.
* 75,134 native RK4 steps, four analytical references fine-grid max
  numerical discrepancy <8.5e−14; aligned nominal original-vs-scaled
  max difference 2.665e−14 across 1000 checkpoints. Position and
  control both normalized dimensionless source quantities, not amps
  or torque.

Two complete CLI reruns initiated with OPENBLAS_NUM_THREADS=1 and =9
produced identical aggregate SHA-256
`ab9ec9e7cf1c1545b8f97ddc729c9bb7b97086fe6275bd69aaaac84906273eab`
on the reviewed runtime; no cross-platform byte guarantee. Source
derivative implementation, step regularization, digital clock,
author full original numerical data and hardware remain unknown.
No full scientific or hardware acceptance.
