# Classic6.1 LuGre Fig8 PID source limit-cycle simulation

Canudas de Wit, Olsson, Åström & Lischinsky, IEEE TAC40(3) (1995)
DOI 10.1109/9.376053. Exact authorized Lund institutional publisher copy,
2,783,197 bytes SHA-256
`f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a`.
Same source as previously reviewed Fig3 friction lag, Fig4 breakaway,
Fig6 stick-slip and observer. Fig8 already has a historical seven-feature
1,440,936-step native witness; this additive corroboration is the ten
selected anchors, independent force-coordinate Radau, convergence and Ki=0
negative for printed p423/PDF page7 Eq10–11 PID position simulation. Original **simulation** plot,
not actual measured hardware. No original image or raw data redistribution.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_lugre_pid_fig8 \
 --pdf /absolute/source.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_LUGRE_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_lugre_pid_fig8.py
```

PDF, shared native RK4 and existing friction helper verified by SHA before
execution, complete result staged then exclusive hard link; no overwrite.
Optional Pillow, SciPy and threadpoolctl only for actual source and independent
reference replay. The minimum native and artifact-panel tests do not need them.

Original Eq10 m*xdd=u-F, Eq11 u=-Kv*v-Kp*(x-xd)-Ki*integral(x-xd).
Original Table I sigma0=1e5, sigma1=sqrt(1e5), sigma2=.4, Fc1, Fs1.5,
Vs.001; m=1kg, Kv6, Kp3, Ki4, xd1m. Source initial friction/integral
state and integration schedule not given explicitly; declare all-zero
position, speed, bristle and integral initial states, no fitted gain or
initial conditions, no actual sampled-controller clock.

Actual source Fig8 300dpi crop. Calibrate x42..724px 0..100s and y538..52px
0..1.5m. Ten pre-reviewed visible position anchors chosen away from axis,
reference line and arrows; verify local ink. Graphical ±3px x/y boxes,
not statistical uncertainty; source time/axis uncertainty not jointly
propagated; comparisons are at time centers. No reconstruction of full
waveform. Ten anchor times approximately 4.4,9.97,15.84,27.57,39.30,
49.56,65.69,75.95,87.68,97.95 seconds.

Two native explicit RK4 grids cap 2ms/1ms, additionally limit step by
0.7/0.35 divided by instantaneous bristle decay rate, end exactly at
each requested checkpoint. Shared existing LuGre friction helper.
Independent stiff Radau reference integrates force-scaled bristle b=sigma0*z
with independent algebraic RHS and analytic Jacobian; rtol1e−8, atol1e−10,
max step50ms. Initial debug attempt with default finite-difference Jacobian
failed (nonfinite intermediate); explicit Jacobian version completed.
The independent reference uses scoped single-thread BLAS, applied after SciPy
loads; both NumPy and SciPy BLAS pools are verified. The canonical JSON records
effective thread count, library implementation/version/architecture and
NumPy/SciPy versions, not incoming thread settings or private paths.
Prior uncontrolled replay (9 BLAS threads) produced 51,556 RHS evaluations
and coarse/fine errors 1.146672809881899e−5 / 8.382165879172732e−7 m;
root uncontrolled replay (1 BLAS thread) produced 51,607 and
1.1466664750603428e−5 / 8.381532397017111e−7 m. This is a real adaptive
solver reduction-order sensitivity, not a source or native disagreement.
No quantization conceals it. Canonical replay uses one BLAS thread and
retains exact unrounded results; byte identity across differing numeric
library versions/architectures is not claimed. Full actual replay with initial
OPENBLAS_NUM_THREADS=1 and =9 independently produced the same canonical
SHA-256 `c2d6ee090e7f6268ae15a07b1ddce82a6f5df4e7350f90cc3d4bcb09fa9d0f09`.
Removing only the new runtime metadata reproduces the earlier independent
root single-thread JSON exactly (all numerical fields).
410 output checkpoints include .25s sampling and graph anchor centers;
these are experiment diagnostics, not actual source sample timing.

- Nominal coarse 542,891 actual native steps, fine 1,085,646; position
  error against independent reference 1.14667e−5 and 8.38153e−7m.
  Both **10/10** anchor center predictions inside graphical boxes;
  late sampled position spans approximately .93601–1.06497m.
- Negative Ki=0 at same physical model and coarse adaptive grid:
  139,782 native steps, independent reference max position error
  2.43136e−6m, source anchor matches **0/10**; late position settles
  around .6620735m rather than source oscillation.

The total 1,768,319 native steps demonstrate conditional reproduction of
selected source simulation positions and integral-dependent behavior.
The match does not identify original solver/timing, guarantee pointwise
agreement outside selected graph anchors, establish stability globally,
or reproduce original physical servo or hardware. All scientific and
hardware acceptance flags remain false.
