# Classic8.7 Colgate/Brown Fig3 source stable/unstable display

Colgate & Brown, ICRA 1994 pp3205–3210, DOI 10.1109/ROBOT.1994.351077.
Exact 6-page authorized university-hosted copy 65,606B SHA-256
`7d49a321b762d768ce32530d3a62813fcbbdb9b18e31ae7631dbcf0d050c0ee2`.
[McGill copy](https://cim.mcgill.ca/~hayward/Teach/papers/Part-II/Colgate-Brown-94.pdf).
This is a separate source Fig3 audit, not duplicate prior Fig4 achievable
impedance or unilateral simulation. Private local source only, no source pixels
or raw waveform records. Original Fig3 is experimental display of examples,
not a fully parameterized physical model.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_colgate_figure3 \
 --pdf /absolute/source.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_COLGATE_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_colgate_figure3.py
```

Exact PDF/native RK4 implementation SHA pinned prior to computation. Output
computed fully before same-parent staged, exclusive hard-link publication.
Existing output paths cannot be overwritten.

Source page4 Fig3 300dpi raster, fixed crop and axis calibration
x18…668px 0…1s; y10…470px +0.1…−0.15rad. The virtual wall 0rad
coincides with the bold printed line. Reviewed unobstructed late extrema in predeclared ±10px horizontal
windows with branch-specific vertical apertures; true extreme pixel row
and plateau midpoint at grayscale threshold150, checked also thresholds
80 and200. Require both flanks to recede at least2px outside plateau,
exclude boundary extreme or monotone side slope, all threshold locations
within ±3px boxes. Stable curve points use local ink checks only.
Six unstable maxima, five unstable minima and six stable display positions.
These are source graphical anchors, not raw timings or inferred whole
trajectories; axis uncertainty not jointly propagated. Original Fig3
configuration, hand force, grip dynamics, inertia, damping, virtual
stiffness and digital timing are unreported for these examples.

All six unstable peak boxes positive and five trough boxes negative,
and six selected stable position boxes positive. Thus a permanent
same-side constraint is incompatible with the **late oscillating graphical
positions**, but actual force, contact gate or sample state is not
measured. No assertion that the stable example has reached zero position,
nor that an infinite-time instability is proved by visual labels.

First two late peaks calibrate period .07076923s =14.13043Hz, first
peak/trough centers define offset .01114130rad and amplitude .03559783rad.
Remaining successive peak periods .07230769–.07384615s. No held extrema
used for calibration. The undamped one-sinusoid display reference predicts
5/8 held times and 0/8 held positions within declared source boxes;
failures retained. Independent review corrected second trough from
a side-slope anchor to actual (477,245), all three thresholds row245.
All other extrema were redetermined under the stronger guard, not just
the reported trough. The second calibration peak contributes timing
only; its amplitude is not fitted. This is not source closed-loop dynamics; it demonstrates
limitations of a fixed one-mode fitted display description.
Actual OEAL RK4 400 ×1ms and 800 ×0.5ms on fitted harmonic reference only,
independent analytic position max errors 6.09422e−7 and 3.80547e−8rad.
No source force reconstruction, impedance/safety/physical acceptance.

Section5 candidate encoder settings 8000/900000cpr and sampling 100/1000Hz
are not identified for Fig3. Nominal source plot angular pixel .00054348rad
vs encoder quanta .00078540 and .00000698rad. At the fitted period the
candidate sample counts per cycle are about7.08 and70.77; these are
conditional resolution comparisons, not source configuration inference.
