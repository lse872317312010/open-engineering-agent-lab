# Katz original dynamometer time records and conditional thermal replay (classic 8.3)

Source: [MIT thesis 1721.1/118671](https://hdl.handle.net/1721.1/118671),
historically reviewed PDF SHA-256
be6bf4780645b138c1a32fda45fb207ce1546ded4b8f7e6d3d7f326ea47ad8d1.
This replay binds the primary [author repository](https://github.com/bgkatz/actuator/tree/de121f7d1f2b97f93e59c13f808778333ce42d49),
commit de121f7d1f2b97f93e59c13f808778333ce42d49, tree
6c3d319b470ea7500a9cc9cc5c844f1584b876b0. The exact PDF is
optional for this data/code diagnostic: MIT legacy and official API
endpoints returned human verification during this run; no bypass
or fresh PDF byte verification. The historical pin is not a receipt
of present PDF access. The author repository was recovered and pinned
commit/tree/blob/local-file bytes verified; no MATLAB execution or
remote fetching during replay.

Prior evidence compared static map/contours and raw pointwise
losses, and replayed the author's synthetic sinusoidal example.
This is different: actual chronological primary dynamometer records
drive the thermal calculation. Author README gives time, torque,
speed, DC voltage/current, flag (semantics unspecified), not measured
temperature. Source exact hashes of README, raw CSV, lookup.mat,
get_motor_performance.m and motor_tester.m are in aggregate receipt
and verifier. Physical net-power proxy = Vdc*Idc − torque*speed.
It is not calibrated instantaneous dissipation under transient
storage/measurement effects. Signed proxy retained (including
negatives); clipping at zero is a separate explicit proxy
sensitivity, not an author loss algorithm or proof of heat.
Author independently fits positive loss_grid and pe_grid; map
input minus raw shaft power is a distinct comparison.

Raw 67,320 rows; time reset before row 33589 produces blocks
33,588/33,732 rows. 25,684 duplicate timestamp rows; sub-sample
timing unknown. Compare mean power within duplicate groups versus
last recorded row. Actual elapsed time between unique timestamps
drives ODE, maximum gap .05 s; no time filled between resets.
For map comparison only timestamps with *every* original row
inside source 100×100 torque/speed grid and contiguous neighboring
intervals enter comparison. Independent bilinear/SciPy interpolation,
no extrapolation or crossing out-of-domain gaps. Disconnected
segments separately start 25°C; sum energies, don't carry temperature.
Longest contiguous segment reported for each block. Whole-block
raw proxies include actual records outside lookup domain.

Author get_motor_performance.m specifies Rth=1.23 K/W, Cth=32 J/K,
Tamb=25°C. Native OEAL RK4 solves continuous scalar temperature
rise with linearly interpolated power over actual elapsed intervals:
CT*dtheta/dt=P-theta/RT. Additional states integrate P and theta/RT
for heat balance. Independent affine-power exact solution compares
native temperature; the first-order author even-grid filter is
independently rederived on each map-loss segment, not executed.
Its first output is already a filter update. No actual starting
temperature or authorization to use thermal estimation far outside
calibrated operating range inferred.

## Actual source evidence

4 block/duplicate-convention rows, 459,400 native RK4 thermal
intervals. 4458 negative instantaneous raw net-power records
(before timestamp grouping). Unique times 20,256 and 21,380.
Lookup independent interpolation difference max 1.137e-13 W;
native thermal exact difference 3.931e-11 K, energy balance
max 2.802e-10 J.

Mean duplicate grouping: whole raw signed/nonnegative proxy peak
conditional temperatures 210.955/211.140°C (block1),
255.748/256.479°C (block2); signed net energy 25.524/40.535 kJ.
Last-row convention raises signed peaks to 211.179/256.466°C.
These are neither measured temperatures nor validated estimates.

All-inside matched intervals cover 243.920/213.764 s (98/353
disconnected segments). Mean map loss energy 20.623/24.981 kJ
vs raw signed proxy 22.000/22.695 kJ; map input minus raw shaft
19.409/23.960 kJ. Differences reverse direction across blocks.
The author's lookup is not independently held experimental data.
Longest common valid segment 132.440/9.763 s; mean map loss
conditional peaks 114.683/48.021°C vs raw signed proxy
122.382/46.208°C; rederived author even-grid map peaks
114.742/48.066°C. Last-row treatment recorded separately.
Second block longest-segment result cannot be compared to
whole-block final temperature.

Reproduce with exact authorized author checkout (SciPy for
MATLAB data and independent interpolation):
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_katz_measured_thermal \
 --author-repo /authorized/local/actuator --out katz-measured-thermal.json
OEAL_KATZ_AUTHOR_REPO=/authorized/local/actuator PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 \
 python -m unittest discover -s tests -p test_classic_katz_measured_thermal.py -v
```
An independently authorized original --source-pdf may optionally
supply the exact historical SHA; this changes only present-byte access
flag. Raw original, author code and MIT thesis not redistributed.
No measured thermal trajectory, actual initial temperature, sensor
synchronization, flag interpretation, loss partition calibration,
full experimental or independent hardware validation.
