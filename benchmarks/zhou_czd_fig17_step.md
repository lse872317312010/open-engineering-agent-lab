# Zhou DP-CZD Fig17 dynamic conditional current step

Existing DOI [10.3390/wevj12010017](https://doi.org/10.3390/wevj12010017),
publisher 22-page CC BY 4.0 VOR 7,566,034 bytes, SHA-256
`5584272594e3bb8a8bfe24e638a898be18e065289a71a23fbbd0316488d7be6c`.
Original text extraction pages15–16 SHA `1a031abc980e17bfa1e9819c4dfcc47b022032480d34c42d8119e279229f8c10`.
Existing strict generic ingestion and prior `frontier_zhou_dp_czd` source
anchors pass. This is distinct from the existing 150-rpm constant current
benchmark; it does not rerun it. No raw measurements, source PDF/graphics,
source waveform reconstruction or author firmware published.

## Source Fig17 numerical print and bounded visible stroke

The source gives 200 rpm and a **measured q current response** from 1.2 to
2.9 A during a load step; load torque waveform, actual reference, I/V acquisition
and speed controller unknown. Text says FOC pulsation 'reduced' .30 to .95 A,
predictive .21 to .09 A. Preserve that literal value and wording; no decimal
correction or author-error conclusion. Figure p16 xrefs163–166 in exact
source are pinned decoded RGB, not raw measurements. Four panels in source
order FOC DM/DP and predictive DM/DP. Red id and blue iq; vertical frame
4/-1 A, approximately301px across5A, grid ±1px/stroke ±2px; two chroma
thresholds45/70, exact x120:245 and750:865, all columns supported. Windows
avoid the legend and broadly bound the early/late visible signal ink, not
exact stationary plateaus or source statistic aperture. Time axes .0–.5s;
source blue trace continues changing between the windows, so no instantaneous
reference step or exact load-step time inferred. No source digitized waveform
or estimated raw samples retained. Range sensitivity only (no statistical CI).

Early visible id total ink span FOC DM [.2475,.3846] A vs DP
[.0330,.1839], nonoverlap; late DM [.2640,.4181] vs DP [.1650,.3010]
overlap. Predictive early DM [.1155,.2508] vs DP [.0330,.2007], late DM
[.1980,.3679] vs DP [.0660,.2007]; both overlap. The .95 A printed number
is not a supported id p-p range in these two windows; this neither rules out
other source windows/definitions nor establishes author error. Visible iq
intervals are recorded separately; no assumption they are constant or that
all four exactly equal source prose1.2/2.9 A. Original ripple definition,
measurement windows and source raw records unknown.

## Conditional native controller

Table2 R1.86Ω, Ld=Lq2.8mH, flux .1091Wb, p4,60V bus, source rated3A
with unknown peak/RMS convention. Table3 period83.3µs rounded, §5 explicit
12kHz switching frequency. Use **conditional sampling at exact reciprocal
1/12000s**, not asserted author DSP timing; exactly900 samples/electrical
cycle at fixed200rpm. Stateless generated source Eq9/10 algebra is reused
with ts input overridden; old compiler source period metadata83.3µs remains
visible. Source Eq3 datasheet constants yield1.724451333V, not independent
operating-point voltage calibration. Use literal Eq2 polarity with a constant
held dq disturbance, no PWM switching, adaptive LMS or actual Vdead feedback.
The conditional plant is source electrically parameterized but fixed speed
oracle: no mechanical load/inertia or outer speed loop reproduction. Assume
id*=0 and iq reference step1.2→2.9A at .15s (2 cycles), not original current
reference/time. Six electrical cycles .45s, first cycle excluded; current
sample at left endpoint, old issued dq voltage + current-sign disturbance
held in that interval; current prediction picks next command at current
sample. The actual-voltage oracle is unavailable independently on hardware.
DP compares sampled sign near threshold with predicted future dq current
transformed at next angle; stale-angle counterfactual transforms at present
angle. Add synthetic ±.08A alternating noise only to phase polarity channel
under .1A absolute true current; predictor dq current exact. Source actual
noise/threshold unknown. 0.05/.1/.2A thresholds, two no-noise comparisons.
Issued radial cap60/√3; applied disturbance may exceed that circle (explicitly
recorded, not feasible switching proof). Conditional 10A abort; flag |i|>3A
as sensitivity only, not source rated convention/protection assertion.

43,200 holds /345,600 RK4 substeps, 8 conditional branches, analytic exact
held-dq complex RL+EMF local endpoint comparison <1.64e-11 A, independent
Eq9/10 algebra. This is local endpoint parity using the same accepted input,
not full independent closed-loop author trajectory. Early second cycle and
late final two cycles, left-end sampled native q/d/phase-A; no interpolation,
phase-A THD strictly harmonics2–20 (not total spectrum) over coherent aperture
and independent direct DFT. D/q sixth peak and p-p separate, dq tracking RMS
against synthetic target; transition first cycle maximum, wrong polarity and
residual on those same regions. No author Fig17 ripple or THD equivalence.

At nominal synthetic noise .08A threshold .1, DP issued vs DM issued:
early RMS .198641 vs .198604A; late .196583 vs .195944; early THD4.15395 vs
4.03163%, late1.73540 vs1.72600%; DP worsens both RMS and THD in this test,
while early id p-p improves .583623→.392755A; late .584457→.583042 nearly
unchanged. Oracle late RMS .0094177A / THD .051614% not a deployable measured
voltage. Stale angle same as DP in this branch, no-noise DP worse than DM;
threshold .2 increases sign errors. All branches2 issued voltage cap events
and2 applied circle exceedances, 7 non-oracle branches3597 endpoints above3A
conditional rating, peak3.094–3.096A vs oracle2.90756A with no >3A endpoints.
These are scope-limited adverse cases, not evidence author implementation fails.
Neither source original numerical acceptance nor hardware acceptance.

## Reproduction

Use absolute canonical separate source and output paths, trusted operator-local
nonconcurrent filesystem. Exact source/dependency hashes before decode,
no-follow directory descriptor, exclusive stage, short-write check/fsync,
atomic no-replace link, cleanup on failure; verify-only exact replay. Not
hostile concurrent rename/power-loss proof. Optional PyMuPDF for source
images; source-data test skips explicitly when dependency/source unavailable.

```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.zhou_czd_fig17_step \
 --pdf /authorized/article.pdf --output /private/fresh.json
# Add --verify-only for exact existing result replay.
OEAL_ZHOU_FIG17_PDF=/authorized/article.pdf OEAL_ZHOU_FIG17_RESULT=/private/fresh.json \
 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m unittest tests.test_zhou_czd_fig17_step
```
