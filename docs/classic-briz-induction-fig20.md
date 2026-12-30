# Classic 5.1 Briz Fig.20 stationary-frame FRF, conditional rated-slip gap

Briz, Degner, Lorenz (2000), DOI 10.1109/28.845057, exact 9-page,
255,219-byte author/institutional PDF SHA-256
`4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10`.
Preserves historical Fig.12/13 RL, Fig.14/15 L estimate, Fig.17 decoupled
and Fig.21 transient evidence. This is a distinct Fig.20 analytical
frequency response (not measured). Fig.19 root locus not reproduced.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_briz_induction_fig20 \
 --pdf /absolute/source.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_BRIZ_FIG20_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_briz_induction_fig20.py
```

Source PDF, native RK4 and prior Fig21 model helper pinned before replay.
Pillow/Poppler only for actual source check; exclusive fresh output,
no overwrite. Exact original graphic and raw data unpublished.

Use source Table II Rs'=0.82Ω, Lσ=.0055H, Lm=.148H, Lr=.150H,
Rr=.36Ω; source bandwidth 200Hz, synchronous fe=0/60/160Hz.
At fixed rotor speed, retain three explicitly conditional slip
hypotheses 0/3/6Hz; rated slip numeric value not specified here.
Assume controller zero multiplier 1 (nominal Fig21 convention);
Fig20's precise author tuning not established. Eq10 printed term
jωe lacks inductance when added to resistance; use explicitly
dimensionally consistent jωeLσ, not silently physicalizing literal
units. Reuse previous source constants and complex PI convention,
Kp=2π200 Lσ, gain g=Kp Rs'/Lσ (classical), or plus jωe Kp
(complex-vector), no back-EMF decoupling. This is a small-signal
linear perturbation about an unspecified operating point.

For stationary-frame excitation fs, synchronous s=j2π(fs-fe).
Eliminate rotor flux and solve scalar impedance:
Q=(Lm/Lr Rr)/(s+ωbr+jωe),
Z=Rs'+Lσ(s+jωe)-(Lm/Lr)ωbr Q, ωbr=Rr/Lr−jωr,
H=(Kp s+g)/(s(Z+Kp)+g).
H(0)=1 where s=0. Wrong-frame negative uses s=j2πfs without
subtracting fe. No fitting rated slip or gains.

Source Fig20 PDF p8/p824 250dpi crop (1000,100)-(2125,1530).
32 selected columns × three source curves × three slip hypotheses
(288 candidate comparisons), magnitude/phase four panels. Upper
axes x288..851, y146..331 magnitude 1.5..0, y384..568 phase
90..−90deg; lower x287..848, y684..868 magnitude, y922..1106
phase. All x axes −800..800Hz. Fixed reviewed row bands exclude
labels/axis; actual black trace support at ±2 columns and ±2 rows.
Initial draft at x640 incorrectly excluded the descending upper
trace; exact enlarged raster confirmed it and corrected to
187..252 before final results. No source mismatch claim from the
incorrect band. No assignment of overlapping curves to individual
fe; graphical envelopes are not pointwise measured/independent
uncertainty, nor joint frequency/ordinate error bounds.

For every assumed slip, correct stationary-to-synchronous mapping
matches 48/48 broad envelope comparisons per controller, *not*
each individual plotted response. Wrong frame matches only
22/48 classical, but still 47/48 complex; broad unions do not
identify correct model or slip. Near classical high-fe peak, local
uppermost ink magnitude box [1.24054,1.27297] at frequency box
[171.9361,183.3037]Hz; uppermost ink is the visible curve not the
60Hz label (verified with enlarged original raster).
Across 101 sampled frequencies in this same box and all three fe,
conditional max ratios 1.05463 / 1.11738 / 1.16254 for slip
0/3/6Hz; all fail upper-ink interval. Sampled maxima, NOT certified
continuous bound. Thus broad union match conceals peak amplitude
failure, and unknown rated slip/gains/figure resolution remain.

Native RK4 direct current/rotor-flux/integrator equations compared
against separately derived scalar impedance solution. 54 cases,
3 fs (−200/180/400Hz) × three fe × three slips × two controller
types, periodic steady initial condition from analytic solution
(verification of dynamics/clock consistency, not settling claim).
20ms each, 50/25us two-grid, max current-ratio error
4.73903e−7 / 2.90826e−8. In addition six genuine zero-state
simulations at fe160Hz, fs180Hz, slip0/3/6, .5s each; fine terminal
ratio residual 6.57555e−5 to 2.90639e−3, retain incomplete settling
rather than equate periodic initialization with actual startup.
Total 244,800 native steps. Source analytic plot, no source
sample/PWM clock, rotor-speed hardware or original measurement.

Actual complete two-environment runs (initial OPENBLAS_NUM_THREADS=1
and 9) matched byte-for-byte: SHA-256
`87ee3c8418653472ae7ed9f8936365e9d17c70b23662806153eeb30cb65af227`.
No cross-platform byte guarantee, no original scientific or hardware
acceptance and no author-error attribution.
