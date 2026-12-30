# Pozo Fortunić v1 normalized source frequency and sampling bounds

Private exact-source diagnostic, DOI 10.48550/arXiv.2608.14937, only
[arXiv v1](https://arxiv.org/abs/2608.14937v1) (14 August 2026).
The arXiv nonexclusive distribution license grants arXiv distribution rights,
not a general CC license. No source PDF, image, or vector path collection is
distributed here. Local input is the exact 9-page PDF, 2,073,024 bytes,
SHA256 8cfb2a42c12de3a10067362ebde682303c2d70fdda4bd017b518d968f7e2de09.
Metadata showed only v1 at review. No claim about later versions.

```sh
PYTHONPATH=src:. python -m benchmarks.pozo_clock_bounds --pdf /absolute/local/article-v1.pdf --out /fresh/result.json
PYTHONPATH=src:. python -m benchmarks.pozo_clock_bounds --pdf /absolute/local/article-v1.pdf --verify-only /fresh/result.json
```

Operator-authorized local source required. Requires pdftotext and PyMuPDF for
vector inspection. Exact source and dependency digests verified before evaluation.
Existing frontier_delay_audit and its 72 trajectory archive are unchanged; this
diagnostic does not revalidate them.

Eq26 is an independent normalized mathematical target, not a confirmation of
the source's upstream Eq19–25 derivation. The common OEAL scalar compiler runs
a separately derived recurrence for 384 real/imaginary phasor steps; direct
complex transfer and expanded squared magnitude are independent references.
Eq30's literal atan loses sign and quadrant: at normalized bandwidth pi/6,
exact complex response phase -105 degrees and delay 2 samples versus literal
-75 degrees and 1 sample. The 12x clock boundary is supported for this target,
not proof of full current-loop performance. Monotonic gain <=1/4 requires
13.68553x; no-resonance <=1/3 is distinct. The limiting gain is solved by the
expanded magnitude polynomial, not fitted to the plot.

Fig3 p5 has two logarithmic axes (normalized motor speed 0.01–1, sampling
frequency 100–20000 Hz). Three fixed fractions .25,.5,1; 13 paths per motor:
one RL term, four bandwidth terms (100/200/400/800 Hz), four acquisition terms,
and four Park terms (conditional ripple 1/2/4/8%). The three identical M1
acquisition paths and two identical M2 paths are retained as drawn; not
independent experiments. Exact outline counts constrain axis interpretation.
The result stores only 78 selected point intervals with path index, calibration,
coordinates and uncertainty (full stroke + 0.5 pt; local slopes <=1).
These are graphical design boundaries, not measurements or actual torque
ripple. Fig2 raster was not extracted/rendered.

Table I's R/L, pole pairs, and mechanical maximum speed define electrical
speed; rounded printed electrical frequency is not used as higher precision.
32 combinations apply Eq32/35 strictly, Eq40 non-strictly. Eq41's maximum is
not always admissible at equality: 20/32 bind a strict term. Next integer
above maximum is one conservative clock, not a hardware clock setting.
Bandwidth is not mathematical spectral support; harmonics, anti-aliasing,
angle conventions, PWM/measurement delay, modulation limits, saturation,
mechanical torque conversion and actual prototype behavior remain outside
scope. No assertion that source Table I's torque ratings are erroneous.
No full source controller, author raw experiment traces, independent hardware
validation or scientific admission.
