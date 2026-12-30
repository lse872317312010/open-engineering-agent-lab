# Kovbasa et al. 2026 GaN inverter dead-time correction

Serhii Kovbasa, Yurii Verbovyi and Yuriy Vynnychuk, Experimental Study
of the Dead-Time Compensation Algorithm for GaN HEMT Based Inverter
for AC Electric Drives, POWER ENGINEERING: economics, technique,
ecology, issue 3 (2026), pp.65–75, 12 October 2026.
DOI 10.20535/1813-5420.3.2026.367385.
Publisher https://ejournal.kpi.ua/peete/en/article/view/367385.
Exact publisher Ukrainian VOR: 11 pages, 593,213 bytes, CC BY 4.0,
https://ejournal.kpi.ua/peete/en/article/download/367385/357355/1904,
SHA-256 b1e72449ef02c2b0313f75dfb5218439a93ca8b775ab20c38467a2e6c5ab88e2.
Generic OEAL paper source ingestion succeeds, exact source/anchors pinned.
Private-use equation glyphs in PDF text require original page visual
confirmation: both pages 2 / 3 pinned exact 180 DPI PPM raster SHA.
No source PDF, images, raw records or author code distributed.

## Reported source conditions and numerical evidence

Two induction motors 0.75 kW and 2.2 kW (NOT PMSM). DC bus 330 V,
PWM 10 kHz, threshold .01 A, six dead-time settings .5 to 3 µs.
Other earlier-study 60 kHz / 50 ns capability is not this experiment's
setting. Source motor L1/L2/Lm .95/.95/.91 H and .28/.28/.27 H;
R1/R2 11/5.1 ohm and 3.2/2.1 ohm, one/two pole pairs. DC excitation
with zero speed command ramps final d voltage 45 V/25 V; source infers
voltage using R1 times phase current, not independent sensed inverter
voltage. Ramp slope, instantaneous derivative/rotor transient and
actual switching edges unavailable. No inference of real switch delay
or diode drop from transfer proxy alone. Dead-zone is reported command
range where output proxy does not exceed 2.5 V. Table 1 summarizes the
experiment/model comparison; it does not separately label the trace
origin of each statistic. Table 2 explicitly summarizes experimental
results. Both are original author aggregate numbers, not raw waveform
samples. Parse 6×8+3×4=60 metric values from the VOR directly.

Paper frequency experiment: flux reference .02→.94 Wb for 0.75 s,
speed ramp begins 1 s and lasts 1 s to 3 Hz **phase current** frequency.
Table 2 reports first-harmonic phase-current amplitude, not THD or
torque ripple. At 1→3 µs, uncorrected amplitude decline 30.0%/37.9447%,
compensated decline 6.5217%/10.5982%; at 3 µs compensation gives
.86 vs .56 A and 2.75 vs 1.57 A, true source reported comparisons.

## Independent measured-summary holdout

Eq1 sign-proportional averaged pole error has magnitude
Vdc*(td+ton−toff)/Ts; Eq4 removes common mode; Eq5 compensation sign
is positive under simplified ΔU=Vdc*td/Ts with beta denominator
sqrt(3), Eq6 thresholded measured polarity and Eq7 adds correction.
For positive d stationary +−− phase signs, ideal phase-a drop
4/3*330 V*td/100 µs, slope 4.4 V/µs. Under a simplified positive-origin
voltage-proxy model the ideal dead-zone width adds the 2.5 V cutoff.
Actual width definition/crossings and ramp transients may differ.
Use first three source dead times .5/1/1.5 µs only to fit either fixed
physical slope plus intercept or unconstrained slope/intercept; predict
last three 2/2.5/3 µs (no random mixing or holdout tuning). A separate
compensated mean is estimated from first three values. These are
deterministic aggregate extrapolation checks within this publication,
not independent hardware or out-of-machine validation.

| Motor, metric | raw ideal RMS V | fixed slope + intercept V | free linear V |
|---|---:|---:|---:|
| .75kW, width | 2.293396 | .363731 | 1.337273 |
| .75kW, max proxy error | 1.733022 | .242625 | .288690 |
| 2.2kW, width | .533417 | .025166 | .038837 |
| 2.2kW, max proxy error | .637286 | .490544 | .025331 |

Fixed physical slope is not universally best. Empirical first-three
slope for max proxy error 4.43/4.09 V/µs, near but not identical
to 4.4. Calibrated intercept is not device delay/drop identification:
R*i is a proxy, source ramp and nonlinear parasitics remain unknown.
The compensated observed error residual is not zero: tail RMS
2.95894/1.67759 V against ideal zero; previous-three residual mean
prediction errors .387714/.081786 V. For width, ideal compensated
baseline is 2.5 V under the stated conditional proxy assumption,
not zero; held-out RMS .670423/.470457 V. Retain the contrary case
for .75 kW where a calibrated compensated width mean is worse
(.849366 V). This demonstrates why calibration scope matters.

## OEAL source model and native coordinate evidence

Compile source Eqs1, 4, 5 and 7 using exact source page anchors and
typed SI voltage/time/dimensionless ports. Eq5 beta square root
is visually pinned (PDF extractor omits radical). Eq6 polarity
wrapper handles threshold boundaries and validates finite inputs.
Physical effective dead-time domain guard rejects nonpositive or
oversized intervals; no switch-level calibration or changes to
real dead time. Use existing native OEAL amplitude-invariant Clarke
and inverse-Clarke; 162 sign-triplet/dead-time cases (including
algebraic common-mode triplets not necessarily current realizable),
compare independent floating-star neutral projection and ideal
sign-matched cancellation. Max error <2e−15 V. Negative text-extraction
branch using beta denominator 3 instead of sqrt(3) leaves up to
4.831535 V residual.

Synthetic periodic sign grids: 84 cases ×720 phase locations,
60,480 compiler evaluations, not sequential source waveform or
native dynamic plant reproduction. Source 3 Hz and conditional
100 Hz stress, peak amplitudes .8/2.53 A from source Table2 1 µs,
reuse as independent sinusoidal test amplitudes across 1/2/3 µs.
Assume middle-of-hold commutation event, no actual PWM switching
timestamp inference. Compare oracle matching event sign, causal
initial sample, previous sample, .015 A alternating current noise,
source Eq3 crossing suppression with oracle look-ahead (not causal
implementation), reversed sign and hypothetical extra 100 ns turn-on
delay. At 3 µs/.8 A/3 Hz, oracle cancellation zero, causal and previous
same 1.04355 V RMS / 6.6 V peak, noisy 1.34722 V RMS / 13.2 V peak;
crossing suppression .491935 V RMS / 6.6 V peak versus event sign.
At conditional 100 Hz, causal 1.99825 V RMS, previous 3.76258 V RMS,
crossing suppression 1.66823 V RMS; reversed sign 26.4 V residual,
timing skew .44 V. No claim these are source measured waveform values.
No native induction motor model in the reviewed OEAL model library,
so no substitute PMSM or fabricated original mechanical experiment.
The existing Clarke/algorithm model is the portable inverter scope.
No hardware, full source or scientific acceptance.

## Reproduce

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_kovbasa_gan_deadtime \
  --pdf /authorized/article.pdf --output /local/fresh-result.json
OEAL_KOVBASA_GAN_PDF=/authorized/article.pdf PYTHONPATH=src:. \
  python -m unittest tests.test_frontier_kovbasa_gan_deadtime
```

Exact source and relevant compiler/source/transform code pinned. Fresh
normalized output in an existing non-linked directory, same-directory
exclusive staging and fsync, no-replace atomic link, parent identity
check. No adversarial-host/power-loss attestation. Source tests skip
explicitly when exact operator-local PDF is not supplied.
