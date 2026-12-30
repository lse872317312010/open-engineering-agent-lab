# Wen/Chen/Yu existing paper: experimental display-only follow-up

DOI [10.3390/en19163745](https://doi.org/10.3390/en19163745), Energies 2026,
19(16), 3745 (21 pages), public publisher version, CC BY 4.0. Exact authorized
local PDF, 16,547,217 bytes SHA-256
`ffdfcf894e5a355fd71d86eca161d1befbde0bc07f9c2125600f302f19bdd876`.
The prior `frontier_wen_rls.py` conditional native Eq11 replay and canonical
entrypoint are unchanged. No additional DOI, native model or synthetic
simulation is added. Raw data are not public, according to the article.
No ADC, time-synchronized voltage, raw FFT, actual measured torque samples,
hardware PI gains or experimental reproduction is claimed.

Run (Poppler pdftoppm 26.05.0 exact pinned raster needed):

```sh
PYTHONPATH=src:. python -m benchmarks.wen_experimental_display \
  --pdf /authorized/wen.pdf --output /local/fresh-result.json
```

Each page15–19 is rendered from exact validated PDF bytes on stdin; all five
1203×1700 RGB PPMs are independently SHA-pinned. PPMs, source images and raw
data are not saved by the CLI or included in the repo. Only aggregate stroke
counts, calibrated intervals and source labels enter the JSON. Crops and
marker positions are fixed from inspection of these precise charts. Bounds
use ±2 px each stroke/marker endpoint and scale-span allowance ±2 px;
wider sensitivity uses ±4 px. They are conservative display-calibration
sensitivity, not instrument uncertainty, a statistical confidence interval,
or guarantees that all oscillations are rendered. Scope medians and visible
peak-to-peak are not time-sample RMS or independently measured ripple.
Use Fig15/16's original common current zero marker and separate colored
inductance zero markers; separate Fig14a speed/current clock (40 ms/div)
from Fig14b current/inductance clock (10 ms/div); don't synchronize the panels.

## Original evidence, including adverse checks

At the article's reported 600 rpm, five pole pairs imply a 50 Hz electrical
fundamental. Nominal 75 N·m load × 600 rpm gives 4.7124 kW, not measured power.
The FFT panels display 0–2 kHz, fundamental bars are clipped and DC excluded.
Fixed calibration of 38 visible nonfundamental 100–1950 Hz bar centers
gives partial RSS, **not full THD**:

| Fig | THD in body | Graphic THD | Visible harmonic RSS (display interval) |
| --- | --- | --- | --- |
| 10 | 14.37% | 14.37% | 3.7527% (3.5098–4.0136) |
| 11 | 8.61% | 8.21% | 4.4394% (4.1813–4.7089) |
| 12 | 5.30% | 5.30% | 3.8222% (3.6325–4.0201) |

Fig11 graphic/body differ by 0.40 percentage points, incompatible with
rounding to two decimals. Fig11 partial displayed band is larger than Fig10
even under the primary allowances, although both whole-THD labels imply a
reduction. Unshown RSS would need to contribute if the bars and reported
THD share the same normalization and disjoint harmonic sums; it is not
observed, and no correction to either figure or proposed method is asserted.
Independent direct square-sum agrees with hypot exactly in this replay.

Fig10/11/12 visible torque stroke p-p centers ~19.572/6.885/4.281 N·m.
Conditional p-p / 75 N·m ratios ~26.10/9.18/5.71%, not the article's
15/6.5/4.2% without its ripple statistic definition. Fig10 body statistic
falls outside the primary display interval but inside wider sensitivity;
don't identify this as an author measurement error. Fig11/12 broad
intervals overlap their source ratios. Visible d/q prediction error strokes
decrease (Fig12 ~0.197/0.197 A p-p). Fig11 ΔLd/ΔLq centers −4.167/+8.167mH,
Fig12 −11.020/+18.421mH; original nominal mismatch −10.8/+19.85mH.
The intervals, which include original trace/scale ambiguity, must be kept.

Fig13 caption says 0→10A; text describes 10→0A; actual display includes
both, with estimated iq centers 9.730/−0.180/9.730 A. Fig14 displayed
speed increment ~262 rpm with wide bound including reported 270 rpm;
its separate iq panel centers shift ~7.669→8.742 A. No cross-panel timing
inference. Fig15 half-flux algorithm has displayed iq centers
10.797/0.664/10.797 A, compared to Fig16 half-R 10.167/0/10.167 A.
These display offsets agree qualitatively with text, but all paired
primary uncertainty intervals overlap; don't infer a significant
quantitative resistance-versus-flux sensitivity or physical cause.
Fig15/16 inductance/current traces use unequal scales, and algorithm-only
parameter perturbations don't imply actual changed motor parameters.

Numerical output has `scientific_acceptance=false` and
`hardware_acceptance=false`. Figure display audit only, no author error,
closed-loop replication, hardware validation, or extra paper admission.
