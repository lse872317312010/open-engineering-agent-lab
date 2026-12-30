# Wang SSFM source-scoped benchmark

Aihui Wang, Xiang Zhang, Hengyi Li, Shengda Gao, Jinkang Dong,
*Friction Parameter Identification and Feedforward Compensation for Joint Motors
in Lower Limb Rehabilitation Robots*, Journal of Robotics and Mechatronics
38(3), 928–937 (2026). DOI https://doi.org/10.20965/jrm.2026.p0928.
Exact version-of-record PDF from
https://www.jstage.jst.go.jp/article/jrobomech/38/3/38_928/_pdf/-char/en.
The 10-page, 3,845,104-byte PDF is CC BY-ND 4.0. The PDF stays operator-local;
no altered figure, original image or waveform is distributed. The benchmark
only reports independently calculated aggregate numerical diagnostics and a
few uncertainty intervals. Source data are not available as raw logs.

## Run

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_wang_ssfm --pdf /authorized/article.pdf --output /local/result.json
```

Optional PyMuPDF and NumPy for exact source display audit; no external code
execution. Source-free algebra and covariance tests use the existing OEAL
compiler. Set OEAL_WANG_SSFM_PDF to the exact authorized file for the optional
display unit test. The CLI requires source PDF and verifies byte identity
before decoding. Exact SHA-256 of PDF:
`4d8a19aca868ee76953fba9c89d3033d4dfc63fdc5b9585ec99fd5f3b3461cf6`.
Fig.5 page 6 xref52 RGB 3024×2423 decoded sample SHA:
`937605835579cfc953f0f382222004ea379d55214dc98764ffe723d8344edd8c`.

## What is established

* Eqs.2–3 use a continuous odd sigmoid and Gaussian blending. Table 1 lists Fc
  .70644 Nm and Fs .62438 Nm, so Fs<Fc; this ordering is intentionally retained,
  not silently corrected. The critical velocity .017762 is printed in m/s
  although text uses angular rad/s; viscous coefficient .36018 is printed
  Nm/s rather than torque per angular rate. Beta 70 is source-specified.
  Numeric angular interpretation is conditional, not a dimensional correction.
  Near zero slope=22.21348 in that assumed torque/angular-rate coordinate;
  the extrapolated odd function and dissipativity are mathematically checked,
  not measured reverse-motion validation.
* Fig.5 horizontal label r/s and vertical N differ from text rad/s and
  Table 1 Nm. The exact raster grid supports 16 positive, 16 negative and
  one zero visible blue marker. Prose gives 16 positive speeds .05..2;
  the visible signed marker centers mirror exactly in original pixels, so
  one cannot treat the 16 opposite points as independent measured trials.
  Marker intervals include colored-pixel aperture and two pixels for grid
  calibration; red overlay obscures some marker arms. Red line intervals
  include visible stroke and two pixels; the x=0 nearly vertical line is
  excluded from per-point comparisons. Signed R² includes the zero at
  mathematical odd origin. These are display approximations, not raw data or
  confidence intervals.
* Positive-only R² of displayed red-vs-marker centers is .86438036; with
  the signed mirrored points and zero it is .99779610, rounding to .998
  reported by source. This is a possible explanation, not evidence of how
  authors computed their raw R². Red tail slope .16150121 and intercept
  .7084544 in plot coordinates versus .36018 and .70644 numeric table
  coefficients; literal Table 1 overlaps only 1/16 displayed red intervals.
  Halving viscous coefficient (unjustified conditional sensitivity) matches
  10/16, and swapping Fc/Fs (also unjustified) matches 2/16. Do not fit or
  reinterpret units to force agreement. Numeric plot x=1 and 2 red intervals
  .8610..8791 and 1.0226..1.0407 vs literal 1.06662 and 1.4268. This is source
  figure/parameter/units ambiguity, not proof of an author error. Relative
  finite-difference parameter Jacobian at source positive speeds has singular
  values 3.00060, .812849, .00046146, ~1.44e-18: a numerical near-null direction
  at this **conditional** evaluation; exact rank at the numerical floor is
  not asserted, nor is a recovered author fit.
* Eqs.8–12 scalar random walk P0=1,Q=1e-6,R=.1; unknown source current/time
  calibration (state is described as motor-drive force in equation narrative,
  measured current in experiment). Independent information-form covariance
  checks 2000 deterministic noiseless samples; steady gain .00315728, time
  constant 316.228 samples and 90% step after 728 samples for declared initial
  1000-sample zero preamble. No conversion to seconds, no claimed source
  filter noise reduction, original initial x or sampling interpretation.
* Existing OEAL dq native plant 1280 held-voltage RK4 substeps across 32 signed
  operating points and four torque-current branch conditions. Assumed PMSM
  R=.5 ohm, Ld=Lq=.003 H, flux=.1 Wb, p=4, J=.02 kg m²,
  no separate viscous term, synthetic Kt=.6 Nm/A, hold 100 us. Each branch
  starts at its own electrical equilibrium; opposing load held at the initial
  model friction torque. Matched current maintains speed (0 numerical change),
  absent, reversed and double-counted viscous compensation change speed by
  up to .0712944, .1425887 and .035995 rad/s across 1 ms. These are independent
  plant sign/port smoke checks, not a fair controller transient comparison,
  continuous friction integration, or author's gait tracking reproduction.
* Source reports 0.27→0.25 degree peak commutation position error (Fig.10)
  and 19.35→8.59 mA current error (Fig.11). These are source narrative only,
  not independently reproduced. The source's torque constant, inertia,
  actual timings, per-condition current traces, raw data, filter update rate,
  and implementation details remain unavailable. Eq.4 labels load mass
  although angular torque/acceleration requires inertia. Current PID Kp=.6,
  velocity .6/.2 and position 30/5 cannot supply those missing conditions.
  Firefly hyperparameters do not supply original input data or seed.

Neither full paper numerical acceptance nor independent hardware acceptance
is claimed.
