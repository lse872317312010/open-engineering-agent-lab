# Hu FSCD Figure 13 measurement display holdout

[Hu et al., 10.1109/TTE.2025.3619989](https://doi.org/10.1109/TTE.2025.3619989),
institutional [accepted manuscript](https://ira.lib.polyu.edu.hk/bitstream/10397/116302/1/Hu_Digital_Current_Control.pdf).
Exact PDF 12pp, 4,287,763 bytes, SHA-256
`785cbaadc2ccc0520bf99ac14cf90da2f4a531fa864be0dd7e69eea1be5c02f6`.
Institutional source permits personal use only; no redistribution of the
source PDF, chart images or trace reconstruction. Operator-local source only.

Previous Fig13 evidence uses first-increment labels. This distinct holdout
measures 13 displayed stair-step epochs k=0..12 (k0 pre-response),
both d and q, all m=1..4. It does not recover ADC samples.
Exact 260dpi page 9 RGB raster 2210×2860, pixel SHA-256
`f20e2a900815866ed84d9a5c4fa94b1cf780119bc53b014ee2e6a6d20fd832d0`.
Calibrate x ref edge25ms, 16.88px per 1ms plot slot, y-axis ticks 0/8A.
At each plateau center, use a seven-pixel wide aperture, shift ±2px,
and test three brightness-difference thresholds. For red q and blue d
ink clusters, retain any competing group whose support is at least 75%
of the strongest. One unresolved threshold/offset is retained rather than
forced and four apertures have competing plausible ink groups. Independent
trace and axis anchors ±1px and ±2px define primary/wide display intervals,
not statistical confidence or hardware error. No interpolation, no unseen
switching ripple inference. Shared vertical axis cancels zero offset for
first-increment diagnostic, retaining conservative ±2px trace/axis guard.

Existing source-conditioned native model (ab3_hu and previous ab4_hu
calibration) is reused without retuning on Fig13. Source 1500rpm, 5 pole pairs,
R=.57Ω, Ld=Lq=3.75mH, Vdc300V, fs=1kHz, fsw=2kHz, n4, K=.5, alphaA=.1,
q ref1.6→6.6A, d0. Effective flux proxy0.08853484Wb frozen from prior Fig12(a)
calibration, not author-measured flux. Nominal determinant normalization and
literal printed-beta alternative retained. Active resistance convention and
actual sampling/angle/switching remain conditional. New 8 narrow replays solely
for this measured holdout: 344 computed periods, 1376 hold slots, no clips,
native and separate analytic paths max6.45e-9A discrepancy. All actual
native sample records retained and slot digest.

Containment out of 52 per axis and candidate: q nominal primary40/wide48,
printed-beta primary35/wide43; d wide51 both. Nominal m3 q misses k2/k11,
m4 q misses k6/k12; m4 d also misses one. Printed-beta m3 q largest wide
miss .699A. The low displayed m4 first increment interval includes zero,
consistent with two-sample command-to-current lag; not a timing proof.
The source displayed increment labels2.15/1.43/.82A remain compatible
with conservative first-difference uncertainty. No model selected or
re-tuned from these holdouts. Complete source numerical/hardware acceptance
not established, no author-error assertion.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.hu_fig13_source_holdout \
 --source-pdf /authorized/local/hu.pdf --out outputs/hu-fig13-holdout
OEAL_HU_SOURCE_PDF=/authorized/local/hu.pdf \
 PYTHONPATH=src:. python -m unittest discover -s tests -p test_hu_fig13_source_holdout.py -v
```
