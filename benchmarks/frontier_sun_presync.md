# Sun 2026 HFI/active-flux transition: source display and conditional ports

Yaoyao Sun, Bochao Du, Sizhe Cheng, Eduardo Galvan, Juan M. Carrasco,
Pengcheng Zhu, Sergio Vazquez, *Observer Pre-Synchronization for Smooth
Transition in Wide-Speed-Range Sensorless Control of IPMSM Drives*,
Electronics 15(16),3526, 8 Aug 2026, DOI
https://doi.org/10.3390/electronics15163526. Exact updated publisher
version-of-record (11 Aug PDF version) from:
https://mdpi-res.com/d_attachment/electronics/electronics-15-03526/article_deploy/electronics-15-03526-v2.pdf.
19 pages, 6,149,940 bytes SHA-256
5e167706a23a14ea97c965e34aa5ce8447611bbd4ac535d12975c4d2ac87165a,
CC BY 4.0. No original/modified source figure, source raw waveform, or
author implementation included. Source stays authorized/operator-local.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_sun_presync --pdf /authorized/article.pdf --output /local/result.json
```

Optional PyMuPDF/NumPy for exact source figure checks. Use
OEAL_SUN_PRESYNC_PDF for exact display unit test. Exact page-clipped **RGB
render** hashes at scale3, not uncompressed embedded raster byte claims:
Fig12 page15 box(47,336,540,522),1479×558,
c3e50b7c469c29a6f217e765b464e4cb74b23799d67f57c0630c71568e7c2e40;
Fig13 page16 box(48,75,540,246),1476×513,
ee896e0c10c68ca50dbadcb016e834b5c95e599d68406a1a94c0328761c2c067.

## Actual source display checks

* Source Fig12 at120 rpm, p=5: red HFI-angle vs blue observer-angle
  vertical-wrap display offsets64 and1.5 px without/with pre-sync. Scope
  zoom5ms/div, approximate69 px/div, ±1px grid and ±5px per visible
  wrap center for stroke/overlap. Conditional angular display intervals
  [13.8857,19.5882] and [0,3.0441] deg include source18 and3 deg.
  Magenta reference-to-observer offsets52 and1.1667 px kept separate.
  This is visible wrap displacement at nominal electrical10Hz,
  not raw sampled angle error statistics or independent transient reproduction.
* Fig13 exact blue HFI weight 10–90% visual aperture from lower zoom
  (20ms/div), 15 and29 px with ±3 pixels per threshold and grid65–69px/div,
  intervals [2.6087,6.4615] and [6.6667,10.7692] ms. These are marked
  10–90% trajectories, not the whole 120–180 rpm traversal.
  Author reports 8ms acceleration,12ms deceleration traversal; no claim
  actual acceleration constant, exact W clock, or full interval measured.
* Fig14/15 reported conventional angular steps39/95deg and speed steps
  110→70/100→70rpm, source narrative only (not read here from raw curves).
  Original raw data/actual PI output clipping/anti-windup/PLL and HFI
  implementation not obtained. No contact or source replay claim.

## Source equation and independent component gates

Table1 R=3.69Ω,Ld=9.141mH,Lq=13.742mH,ψ=.034Wb,p=5. Source current
control and sampling10kHz, speed loop1kHz, HFI5kHz, VSI70V,
20V square-wave injection. Table2 lists normalized **discrete**
implementation coefficients, including Kps=60,Kis=200, speed base1200rpm,
current base30A. Do not infer SI continuous gains or saturation/back-calc
coefficients. Eq20's nominal active flux magnitude assumes id=0; actual
ψe=ψf+(Ld−Lq)id. Eq21 radial feedback gain8e4. Eq36 pre-sync tangent and
Eq37 add orthogonal correction. Eq38 slope λ=200 in per-unit speed.
The final branch is printed n>=nhigh despite |n| elsewhere; literal
negative high-speed branch is undefined. Absolute-speed interpretation
is a declared conditional continuation and is even, not a claim about
author implementation.

63 compiled vector/injection arithmetic checks against independent complex
unit vector calculation, difference0. Numeric boundary weight continuous
but inside derivative −.00112304 per rpm vs outside0; source claims C0
not C1. Midpoint derivative −.04223197 per rpm. Scalar wrap interpolation
179↔−179 yields0deg while unit-vector blend gives180deg (represented −180);
midpoint norm.9998477. At 179deg separation very low norm.0087265,
exact 180deg at W=.5 is undefined and explicitly rejected rather than
returning arbitrary atan2. Source 5kHz square-wave HFI at10kHz sampling
has alternating sample signs for declared aligned carrier phase; one
sample phase error reverses a synchronous sign-demodulation product.
This is a clock witness, not source HFI waveform or observer replay.

## Conditional OEAL native port and observer check

Existing native PMSM derivative/FOC transforms, source electrical
parameters; motor inertia unused, prescribed mechanical speed. Synthetic
iq=1 A, id=0 and id=-1A (field weakening sensitivity), exact equilibrium
voltage for each held speed, native RK4 4 substeps. Profile 500 holds at
120rpm, 80 rising holds (8ms), 100 holds180rpm, 120 falling holds (12ms);
1600 unique native periods and6400 native substeps over two electrical
traces. The rotating analytic stator-voltage integral independently checks
native flux increment/current/transform, max4.003e−16 in respective ports.
No switching, HFI injection, real mechanical plant, or voltage/ADC noise
claimed.

Six 800-hold conditional observer trajectories with ideal HFI angle proxy.
Initial active flux 18deg behind physical angle. Explicit Euler radial
and tangent correction from Eq37, exact equilibrium rotating flux input;
chosen continuous proportional60/s, integral200/s² for illustration only,
**not** the source's normalized discrete coefficients. Source limiter/
back-calculation unavailable and not assigned. Fixed u_sync per hold;
120 independent local 16-substep fine RK4 observer comparisons (20 each),
max local conditional Euler vs fine difference3.717e−6 Wb; compiled
correction vs independent complex algebra max1.831e−15. Native plant
is not original co-simulation and no source PLL/HFI feedback loops.

Pretransition observer and fused-transition max errors respectively:
no pre-sync1.82115/2.13153deg, conditional presync.83480/.59239deg;
reversed tangent150.13233/140.87565deg; +3deg HFI bias2.69470/2.99972deg;
stale HFI end-label.83480/.57787deg. Stale introduces up to.54deg
pure HFI phase epoch shift but in this specific trace the fused max
is slightly *lower*; retain counterexample and do not assert always
worsening. Field weakening id=-1A true active flux .038601Wb vs assumed
nominal .034, conditional error4.91580/6.06480deg. These are model/port
sensitivity diagnostics and do not explain author's observed exact 18→3deg.

No full original controller, author PLL/HFI numerical reproduction,
source waveform, scientific acceptance, or independent hardware claim.
