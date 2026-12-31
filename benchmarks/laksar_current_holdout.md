# Laksar five-phase: measured CH8 time-separated harmonic/map diagnostic

Existing IEEE TIE DOI10.1109/TIE.2025.3618891, author dataset
DOI10.5281/zenodo.21467737 (CC BY4.0 data) and repository commit
ea34c10b47defc79373761a32e748037a66b691e. Exact existing twelve files
authenticated by prior frontier_laksar_fivephase decoder, plus
`grid_calc.m` 1945B SHA ec66f023f7a0908b8f70aa687b28ee5eeac1b6ab2cba74fffd590ae489d07c70
and Git blob abcf8a408b5950b7b5c4d821407db78ae9b31c04. Source software
license and IEEE PDF binary not established; source code never executes.
The map is Machine2 850×804, 30A/13V numerical domain, five phases,
eight pole pairs, 616,088 finite nodes. This is separate from previous
whole-record harmonic fit and broad map fit comparison; it does not
repeat those experiments or compare every grid point. Original raw
scope records/map coefficients and source code remain operator-local.

## Coordinate and train/holdout policy

Source `grid_calc.m` explicitly defines c_mech_speed=30/(π pp);
its grid input mechanical rpm divided by this coefficient is electrical
rad/s. Source `Transform.m` phase relation d1 cos θ − q1 sin θ +
d3 cos3θ − q3 sin3θ: hence complex harmonics C1=d1+jq1, C3=d3+jq3.
Measured scope channel CH8 metadata A, no independently calibrated gain,
rotor reference, actual Machine2 identity, actual torque, operating
point, phase orientation, current reference/measured mapping, or
controller clock. CH7 metadata V has exactly the same 1,500,000 time
stamps at200ns acquisition; no voltage calibration or controller/PWM
interpretation. CH8 actual source records first750,000 training,
last750,000 held out, contiguous disjoint samples of **one recording**;
not independent trials nor a source train/test split.

Train frequency only: decimation stride100 (50kHz sampled subset)
Hann FFT search50–300Hz, one-bin interval bounded minimization of
DC + 1st and3rd sine/cosine regression residual. Decimation is a
frequency-seed hypothesis only, not an antialias filter. Full half-record
least squares at frozen train frequency; independent Gram normal system
coefficient reference, full rank and condition recorded. Held-out
harmonic fit at the same frozen training frequency measures signature
for comparison, independent holdout-only frequency diagnostic never
affects selection/prediction. Invariant phase arg(C3)−3arg(C1) modulo
2π removes a constant rotor-angle rotation, not orientation reversal,
different frequency, arbitrary channel gain or time-varying operating
point. Zero magnitude yields undefined phase/ratio rather than a
fabricated angle.

Conditional unit gain, positive electrical frequency w=2π f; nearest
source map speed column only, no extrapolation or inter-cell fit.
Ascending grid deterministic lower index on exact speed tie. Training
fundamental peak magnitude alone selects absolute nearest valid map
torque row; all exact error ties within1e−10A retained, plus all nodes
within0.1A of best error as engineering ambiguity band (not confidence
interval). No held-out selection/tuning. For each retained row rotate
map fundamental to train measured phase, third harmonic rotated by
the cube; copy train DC offset (unknown metrology). Predict held-out
CH8 at frozen frequency and phase; aggregate direct RMS for tied best
against independent Gram energy, compare all retained near candidates.
Baseline is direct fitted train harmonic model evaluated on held
samples, not author controller. Conditional wrong speed divide/multiply
pole pairs and swapped fundamental/third as explicit adverse branches.
No map/hardware or current-loop reconstruction.

## Actual results

Train f180.777617Hz, held diagnostic180.740797Hz, conditional
mechanical1355.832rpm under 8pp. Train1st18.62876A/third3.59511A/
invariant2.259843rad, hold18.61177/3.58396/2.256597.
Held direct training-only harmonic baseline RMS2.162911A.
Nearest electrical map column1136.137617rad/s: five ambiguity
rows4.53–4.57Nm, unique training best4.55Nm, map fundamental18.62003A
(training error .00873A). Held third2.044515 vs3.583961A discrepancy
1.539447A, invariant residual .0648613rad, prediction RMS2.410672A.
All five near candidates RMS2.404409–2.418626A worse than baseline.
Wrong divide p column142.721420rad/s same nominal torque but map
third.457502A, invariant residual .762112rad, held RMS3.172704A;
multiply p out-of-domain; swapped harmonics RMS23.046796A.
Map torque4.55Nm is conditional selected coordinate, **not measured
torque**. These are source-data/model compatibility gaps under
declared hypotheses, not author error, hardware fail, original
scientific acceptance or native dynamic control.

## Reproduction

Source/authentication before MAT decoding, canonical separate trusted
nonconcurrent workspace, exclusive stage with full-write guard/fsync,
no-replace link, cleanup and verify-only exact replay (no hostile
concurrent directory or power-loss proof). NumPy plus SciPy optional
for actual MAT/frequency optimization. No external author code.
```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.laksar_current_holdout \
 --source /authorized/laksar --output /private/fresh.json
# Add --verify-only for exact replay.
OEAL_LAKSAR_HOLDOUT_SOURCE=/authorized/laksar OEAL_LAKSAR_HOLDOUT_RESULT=/private/fresh.json \
 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m unittest tests.test_laksar_current_holdout
```
