# Wang FOQR-ESO printed IRID operator witness

Xiaohong Wang, Zhaoqi Zhou, Likai Zheng, Ying Luo,
*Fractional-Order Quasi-Resonant Extended State Observer for Position Error
Compensation in PMSM Sensorless Control*, Fractal and Fractional 10(7),
491, 20 July 2026. [DOI 10.3390/fractalfract10070491](https://www.mdpi.com/2504-3110/10/7/491).
Exact publisher HTML Eq.56 and Table 1, Section 5, and full Figure 11
reviewed (CC BY publisher page). The typed transcription digest is
not publisher PDF bytes. Raw code/data are request-only.

Run with the exact full-resolution public Figure 11 PNG bytes acquired
through the source link:

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_wang_foqr --fig11 fractalfract-10-00491-g011.png
```

Optional Pillow is needed only for verified PNG decoding. Exact source size
and byte SHA-256 are checked before optional import. Separate RGB digest
pins rendered content. Figure PNG itself is not embedded. Source figure
retrieved at the direct primary publisher URL in code; adapter requires
the actual 28,612-byte publisher PNG (2275 × 1735 indexed pixels), not a
screenshot, resized preview or approximate re-encoding. The pinned direct
PNG SHA-256 is `b8600ccbef949ac3524b4262a516060cfeffcc77964fe153187ec3733813f6a1`.
Decoded RGB SHA-256 is `adb8deddea8d1abb9f8fdc79bbd356b95f675d4c4bb72855dbb89af27e7eb6df`.

## Printed coefficient and source figure gate

Equation 56 prints a fifth-order rational approximation of s^1.2
at 16 kHz. OEAL paper-source/algorithm compiler generates the **literal**
difference equation with 10 delayed state registers, old-state updates,
and the exact printed coefficients. The numeric operator uses a normalized
current input (1 A scale) and numerical output values of the fractional
derivative; no integer-only unit checker represents fractional physical
dimensions here. It is not the 13-state implemented FOQR observer,
just the standalone printed fractional operator.

Literal poles are inside the unit circle (maximum radius .962794);
a zero exceeds unity (1.045972). This does not establish FOQR-ESO
closed-loop stability. The literal rational operator has DC gain
−8032.1285 and its unit step converges to that value; ideal derivative
of a constant has zero steady output. Summing last-decimal coefficient
rounding bounds gives numerator DC sum interval [−.0019,.0013],
including zero; the observed conditioning sensitivity does not identify
the original unrounded coefficients. Do not silently force DC cancellation
or infer author implementation from a new fit.

Figure 11's blue dashed approximation is independent published evidence.
Log-frequency axis maps x268..2219 to 1..10000 Hz, magnitude y685..115
to 0..100 dB, phase y1201..872/1530 to 0 and ±180 degrees. Legend is
excluded. Each target is matched to the nearest visible blue column
within 23 original pixels; comparison uses its actual raster-equivalent
frequency, not target label. Conservative ±7 original-pixel vertical reading
allowance gives 1.228 dB / 3.830 degrees. At 1 Hz visible 34.2105 dB vs
literal 78.0965 dB. At the visible 114.40 Hz column, 68.3333 vs 77.8724 dB;
at 251.66 Hz, 77.3684 vs 79.4628 dB. Nine of 18 magnitude/phase comparisons fall outside
this simple reading uncertainty (remaining nine retained). At 800 Hz
and above through 7.9 kHz measured visible blue trace is consistent
within the reading allowance, so the discrepancy is frequency-dependent.
Plot extends to 10 kHz; no literal source sampled response claim is
made beyond 8 kHz Nyquist.

## Conditional native electrical input witness

Table 1: R=1.875 Ω, Ld=Lq=4.4 mH, flux=.0733 Wb, four pole pairs.
Author physical experiments at 300, 600, 2000 rpm, 16 kHz PWM, 2 µs
deadtime and encoder validation. Sixth harmonics are 120, 240, 800 Hz.
Rated load conditions are not reconstructed. No DC bus, exact PWM
epoch, full-precision IRID coefficients, FOQR damping setting matched
to IOQR, nor observer update schedule are supplied in sufficient detail.

For each source speed and sample rate, a **synthetic unit 1 V d-axis
sinusoidal excitation** at sixth order with q-axis equilibrium BEMF
voltage is applied to the existing OEAL native fixed-speed PMSM
electrical helper under ideal unlimited stationary voltage hold.
Inertia is an unused placeholder; no mechanical plant or saturation
assertion. This is a native current-port input, not simulation of actual
FOQR observer feedback or physical voltage inverter loss. The independent
reference integrates complex stationary current exactly per hold, then
rotates back to dq. The literal generated Eq.56 processes the sampled
native d-current; direct independent shift-history recurrence and
frequency response polynomial provide checks. All three cases ×1600
holds ×4 RK4 substeps: 4800 native holds, 19200 numerical substeps,
max native vs exact error 5.503e-9 A; max compiler/direct history error
2.665e-9 including unit-step path; coherent 800-sample phasor relative
difference max 6.112e-11.

At sixth-order frequencies literal magnitudes 77.8949, 79.2653, 89.0423 dB
vs ideal 69.0567, 76.2814, 88.8305 dB, respectively. Source fractional
coefficient sensitivity matters substantially at 300/600 rpm. The
printed operator's failure to match its own plotted low-frequency
approximation remains explicit, not compensated by speculative parameter
changes. Fig.11 and published experiment claims do not verify this rounded
realization. No native closed loop, author original numerical reproduction,
or independent hardware acceptance is admitted.

The source Eq.28 damping is described as matched to the original IOQR
passband, not independently recoverable from the printed subsection.
Its fractional frequency scale and actual sampled realization are
not guessed. Data/simulation code remain author-request-only.
