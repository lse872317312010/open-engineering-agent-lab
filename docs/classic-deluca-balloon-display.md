# Classic8.5 De Luca et al. original balloon experiment residual/speed display

De Luca, Albu-Schäffer, Haddadin & Hirzinger, IROS 2006 pp1623–1630,
DOI 10.1109/IROS.2006.282053. Exact 8-page author copy, 1,168,436 bytes,
SHA-256 `af39f2424cf90ab87cebc397d0f8c6c6954b5feb2f98eac0bb3d4f08b3f424db`.
[Author PDF](https://www.diag.uniroma1.it/~deluca/pHRI_elective/IROS06_ADL_etal_CollisionDetectionReaction_DLRIII.pdf).
This supplement is distinct from earlier Eq20–25 passivity inequality.
Private source only; no source pixels or line records in the patch.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_deluca_balloon_display \
 --pdf /absolute/source.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_DELUCA_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_deluca_balloon_display.py
```

Exact PDF and native RK4 implementation SHA pinned; full result computed before
exclusive same-parent staged publication. Existing destinations rejected.
In Fig3–6 p1629, three visually distinct colors are selected, strategies
0 magenta, 2 yellow, 3 green only. Strategies 1 red and 4 black not
quantified; no general ranking. Original balloon experiment uses 10/100deg/s
cruise references, and joint4 residual r4 plus joint velocity. 240dpi raster,
independent predeclared axes, 0.45–1.00s common display window,
5ms center grid, ±3 horizontal pixels, vertical ink plus ±1.5px and
independent ±1px vertical anchors. No missing points filled. Axis x
calibration is fixed; no statistical confidence or guarantee of continuous
or global peaks. Supports given per trace.

Selected residual peak center/box Nm:
- slow magenta35.789 [35.279,36.300], yellow10.099 [9.334,11.120],
  green10.184 [8.823,11.035].
- fast magenta33.762 [33.242,34.282], yellow30.217 [28.800,31.635],
  green32.958 [30.595,35.038].

Fast green and magenta boxes overlap; fast yellow box lower than magenta in
the sampled display. This is not an independent claim about **peak contact
torque**. Eq22 is an observer residual; source KI=25/s nominal time constant
0.04s, not a true instantaneous force sensor. No deconvolution, attribution,
safety criterion, or author error. Source describes one-step delay and
communication delay separately; those cannot be identified from these
pixel plots. The selected velocity minima are also graphical, not actual
measured contact velocities or all-joint motion.

## Conditional graphical product (not mechanical work)

An additional numerical check multiplies the two **display** center candidates
r4 and qdot4 in SI angular units on consecutive supported 5ms intervals.
The two panels' plotted time labels are assumed aligned for this diagnostic,
not verified instrument synchronization. 656 supported original display
intervals across six color/speed combinations, missing support excluded.
Existing OEAL RK4 integrates each linear × linear product, independent exact
quadratic formula max error ≤5.56e−17. Center integral values retain sign;
negative proxy is not contact energy, impulse, dissipation, passivity proof,
HIC, actual torque/force or human safety. Intervals and support differ
among curves; no quantitative cross-strategy work comparison. No original
controller reconstruction or physical intervention. All scientific and hardware
acceptance flags remain false.
