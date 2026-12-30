# Wohlleben four-bar source data integrity and independent discrepancy replay

Wohlleben, Röder, Ebel, Muth, Sextro and Eberhard, *Hybrid modeling of
multibody systems: Comparison of two discrepancy models for trajectory
prediction*, PAMM 24:e202400027 (2024), [article DOI](https://doi.org/10.1002/pamm.202400027).
Exact public 16-page VOR PDF (CC BY-NC) via [German National Library](https://d-nb.info/1347963278/34),
1,474,697 bytes, SHA256 4dbf68c5da43203b332cd8ed235479b260cc9a3753a55ed109e6bc894e09b7db.
The official [DaRUS V1 dataset](https://doi.org/10.18419/DARUS-4152) is
CC BY 4.0. The publication's LUT institutional index explicitly links the dataset.
Selected exact 14 files: 12 raw logs (three repeats for each Stair0/Sine0
× empty/honey) plus their two input schedules. Verify metadata SHA and each
official file ID, length, MD5 and independent SHA; no raw data redistribution.
Stair1 is source Fig3's physical model example, not Section4's training/test
Stair0. Obtain locally named files via official
`https://darus.uni-stuttgart.de/api/access/datafile/{id}`, IDs and hashes
are in PINS. The metadata endpoint is
`https://darus.uni-stuttgart.de/api/datasets/:persistentId/?persistentId=doi:10.18419/DARUS-4152`.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_wohlleben_fourbar /absolute/source
OEAL_WOHLLEBEN_ROOT=/absolute/source PYTHONPATH=src:. python -m unittest discover -s tests -p test_frontier_wohlleben_fourbar.py
```

## Measured port and encoding failure

149,963 actual rows, 12 trajectories at median 4 ms, not PWM/current-loop
timing. All goal commands outside ±12 ms transition neighborhoods agree
with original schedules to within 0.010001 mA (export rounding). The
position channel wraps ±π; unwrap before angle difference. Every file has
wrap events. Raw differentiated speed is quantized. Offline bin averaging
at 0.1 second emulates independent 250→10 Hz preprocessing, not exact
authors' smoothing or a causal live filter.

Actual Sine0 files contain 19 present-current samples at 176251.5 to
176289.15625 mA (5 of 6 repeats; Stair0 none), all at zero current goal.
[Official ROBOTIS XH430-W350-R manual](https://emanual.robotis.com/docs/en/dxl/x/xh430-w350/)
specifies register 126 as 2 bytes with 2.69 mA per count and negative values
in two's complement. Subtract 65536 counts only for verified values in
unsigned high-half range; this yields small negative physical candidates
−40.35 to −2.69 mA. Numeric rounding tolerance 0.03 mA covers float32 exports;
reject nonquantized, out-of-range or excessive current values. The
configured device current limit is not known; 648 counts is the manual's
family maximum. Do not assume what the authors' logger or preprocessing
did. Paper describes prescribed input ramps, not necessarily use of raw
present current. Original raw evidence retained separately. Maximum raw
goal RMSE about 3526 mA versus 2.55 mA after signed candidate decode for
empty Sine0 repeat00; honey Sine0 repeat02 2035.85→2.404 mA.

## Independent conditional comparison, not original paper model

Source authors use a Neweul-M2 conservative multibody model (exact mass,
inertia, numerical damping not disclosed in paper text) and GPR exponential
kernel acceleration discrepancy (Eq9–10) or velocity discrepancy
(Eq12–15). Their fitted GPR weights, ramp width, exact original replicate
split and other model data not recovered. The independent model is a
low-dimensional linear periodic angular acceleration surrogate using
sin/cos position, velocity, cross terms and current. It is explicitly not
the source physical linkage dynamics or GPR. Fit base only on empty
repeats00/01 of both families; fit residual only on honey repeats00/01 of
each family separately. Both test families use held-out repeat02. Because
base already uses both families, cross-family residual transfer is not
complete signal-family holdout of the entire model. Discrete model adds
velocity residual after base RK4, then trapezoidal angle update as source
Eq14–15. Continuous model integrates independent acceleration residual.
1996 actual held-out state acceleration probes through OEAL compiler,
max difference <8e−16 rad/s² against independent algebra. Use 4 RK4
substeps for each .1 s hold; current is interpolated from recorded bin
means (exogenous offline input, not a live current controller). No raw
waveforms or model training assets redistributed.

Test 108 aggregate conditions: signed/goal/raw port, two residual families,
two test families, base/continuous/discrete, 0.1/1/10 s non-overlap
rollouts. Raw unsanitized column is a nonphysical diagnostic negative
control only. 10 s windows are very few (3 Stair0 / 5 Sine0), not broad
statistical acceptance. For Stair0 residual fit → Sine0 held-out:
10 s position RMS base 7.737 rad; signed continuous 0.916, discrete 1.088;
goal continuous 0.657, discrete 0.863; raw continuous 4.979, discrete 4.754.
Velocity RMS signed continuous 0.366 vs discrete 0.355 rad/s. The goal
port can outperform measured-current surrogate; do not claim universal
advantage of correction, continuous or discrete models. This is not a
reproduction of original Table 5/6 RMSE, no original closed loop or
independent physical hardware acceptance. No original source code executed.
