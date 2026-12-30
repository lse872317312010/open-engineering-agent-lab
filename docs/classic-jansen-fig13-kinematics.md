# Classic5.5 Jansen Fig13 source position/velocity display consistency

Jansen & Lorenz 1995, DOI 10.1109/28.370269, exact institutional
8-page PDF 806,131 bytes, SHA-256
`a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34`.
Preserve Fig8 loading, Fig10 modulation and Fig12 PWM-clock evidence.
This is a distinct source Fig13 (printed p246/PDF7), original
estimated and measured low/zero-speed traces, 33% flux and 10% torque.
The text after Eq16 says post-summation estimated velocity retains
the derivative relationship to position. Source position axes electrical
radians, speed p.u.; precise normalization/sign/recording synchronization
of the displayed traces not established here. Original Luenberger
gains and source raw time series still unavailable.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_jansen_fig13_kinematics \
 --pdf /absolute/source.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_JANSEN_FIG13_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_jansen_fig13_kinematics.py
```

Exact PDF/native RK4 hashes checked; optional Pillow, Poppler and
SciPy ndimage connected-component only for actual source; no SciPy
native integration. Exclusive fresh staged output, no overwrite.
No original picture or reconstructed raw waveform distributed.

Source 300dpi crop (350,980)-(1300,2120), x186..895 0..2s.
Four panel boundaries at x191: y81,326.5,571.5,814.5,1059.5;
x890: 83.5,328.5,572.5,817.5,1062.5; linear skew correction.
Position 0..2π, speed −.1..+.1p.u. Threshold grayscale<130,
unique largest 8-connected trace component spanning each selected
window; for speed full displayed time range trace component, but
only selected window integrals retained. Source graph components
may contain touching grid dots; local position/velocity aperture
keeps actual ink min/max ±2 rows. Position endpoint ±2 columns,
source speed integral lower/upper trapezoids over all 25 discrete
endpoint aperture combinations, not a guaranteed continuous
source-time error bound. The two visibly steep estimated speed
columns x332/807 were reviewed before permitting widths up to
20px, and position endpoints up to36px to retain scan stair-steps.
Wrap-adjacent and ambiguous endpoints were excluded; none of final
windows includes a 2π reset. No interpolation over source gaps.
Graphical bounds, not statistical/measurement uncertainty.

Train only one measured late window x855..870,
1.8872..1.9295s. Measured source Δθ center 2.420975rad and
speed integral −.003138126p.u.·s: center conversion
−771.4715 rad/(p.u.·s), conservative signed box
[−1628.3858, −390.1148]. Wide box cannot identify normalization.
No training use of estimated channel or any held window. Eight
temporally disjoint wrap-free windows on each channel (16 total)
evaluated with ±2π60 and ±2π120 fixed hypotheses, plus the single
measured calibration interval; these are hypotheses not the
author's specified base. The source rated 60Hz induction machine
does not establish Fig13 displayed speed base or angle sign.

Display interval overlap counts (measured / estimated, eight each):
* +2π60: 1/8,1/8; +2π120: 0/8,0/8.
* −2π60: 2/8,5/8; −2π120: 6/8,7/8.
* Wide measured-trained negative scale: 7/8,8/8.

A global opposite-sign 120Hz-base hypothesis is better but not
sufficient; do not infer author's sign, pole-count or normalization
error. Fixed −2π120 failures: measured1.3089–1.4640s near zero
(source Δθ [−.25333,.31254]rad, predicted [−1.33216,−.55787]),
measured1.5346–1.6756s (source [3.34732,4.24829], predicted
[1.96048,2.90175]), estimated .2934–.4203s (source
[2.38447,3.15320], predicted [4.32338,5.83236]).
Even wide calibrated box fails measured near-zero window
(predicted [−2.87709,−.28865] vs source [−.25333,.31254]).
That residual is only a graphical/aperture condition, not proof
of true dynamics, source error or phase shift; no timing fit added.

Native RK4 integrates the piecewise-linear sampled display center
speed in p.u.·s (one/two substeps per pixel segment), independent
exact trapezoid comparison, 1,731 native integration steps total.
Max coarse/fine errors 8.67e−19/1.73e−18 p.u.·s; conversion
interval products are independent arithmetic, not a plant simulation
or author observer. Pixel integral itself is a conditional approximation
of original speed display; no claim recovered 16kHz data. Source
estimated speed distortion, deadtime and low regulator bandwidth
are noted by authors, but not identified as cause of our discrepancies.

Two full CLI runs initiated OPENBLAS_NUM_THREADS=1 and 9 exact
same SHA-256
`67519e380607ea8a88a43d563472ed0b7ed0d87f3fcfc71419c3eefcb8aa4dba`
on reviewed runtime. No cross-platform byte guarantee. Prior Fig12
clock and original model remain separate; no full scientific,
observer, or hardware acceptance.
