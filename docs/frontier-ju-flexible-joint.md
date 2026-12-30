# Ju et al. flexible-joint robot source Fig5 conditional load-mode audit

Ju, Zhao, Zhang & Liu, Algorithms 11(11), 189 (2018),
DOI 10.3390/a11110189. Exact public publisher PDF 14 pages, 3,112,839 bytes,
SHA-256 `49f258ac38da805e0bff8a3bce9a79caa214513715e25972995829428deefaba`.
[Publisher version](https://mdpi-res.com/d_attachment/algorithms/algorithms-11-00189/article_deploy/algorithms-11-00189.pdf).
Civilian industrial robot experimental fixture. Source local only; no source
PDF, source pixels, or raw records in the patch.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_ju_flexible_joint \
 --pdf /absolute/source.pdf --output /absolute/result.json
PYTHONPATH=src:. OEAL_JU_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_frontier_ju_flexible_joint.py
```

The paper applies 22V for 10s with fourth-order smoothing and 5ms sampling in
Sec.3, but the CAD inertias, full motor constants, gear ratio and filter
realization are not supplied numerically. This experiment does not solve the
unreported full motor/drive model or fuzzy PID, nor claim independent hardware.
It specifically tests the blue **new estimation**, not gray experimental data,
on the displayed first five seconds of Fig.5a p.7. Fig.4a blue motor-side
plateau center from visible raster ink is 57.70270rad/s and is treated as a
prescribed constant joint-I velocity, not recovered original input samples.

Eight peaks from eight declared disjoint time windows, 240dpi graph ticks,
legend band excluded. Each peak box is the near-top span (2px vertical)
with ±2px x padding and vertical box top+4 to top−2px. The calibrated axes
are not independently perturbed; these are declared pixel boxes, not
statistical confidence intervals or certified complete data.
Fig.5b source residual blue ink visible in interior is approximately
−4.90494 to +3.80228rad/s; this is graphical support for the paper's displayed
identification error, not an independent held-out measurement.

## Model boundary

Source Eq.9, identified K=.00183Nm/rad, C2=5.65e−6 treated as Nms/rad and
f2=.00142Nm opposing positive motion. Source damping units printed
N/(rad/s), treated as torque/velocity in Eq.9; source pre-ID K=.002285.
With prescribed omega1 and ratio-one equivalent output coordinates,
J2*omega2_dot = K*(theta1-theta2)-C2*omega2-f2. Existing OEAL
joint_rhs evaluates load torque and load acceleration, no motor state
integrated; the motor inertia placeholder is unused. At first observed
positive speed maximum acceleration is zero. Initial relative angle follows
the equation with f2 and C2; initial speed comes from first graph peak.
First two peak time centers set conditional damped period .58892356s.
No later peaks used to determine inertia. The quadratic for inertia gives
two positive roots 4.36218e−9 and 1.607279e−5 kg·m². Small root decay
647.61185/s would extinguish displayed peak excess by the second peak;
visible second/first excess ratio .88884 excludes that root under constant
input. Large root decay .175763/s. This is conditional parameter inference,
not author CAD inertia.

Six later peak-center queries use nearest 5ms native time (no extrapolation).
With identified stiffness and large root, five of six predictions are within
declared source display vertical boxes, one fails. Pre-identification
stiffness at the same conditional inertia gives zero of six inside; this
is not reidentification or an exhaustive uncertainty envelope. Graph timing,
initial condition, prescribed input, and parameter uncertainty are not
propagated jointly; center comparisons only. Two branches at 5ms and 2.5ms
actual 5100 native RK4 intervals total. Independent analytic damped sinusoid
reference errors 7.9410e−5/4.9813e−6rad/s identified, and
1.3934e−4/8.7047e−6rad/s pre-ID. No original hardware, raw sample,
author-model or full closed-loop scientific acceptance.
