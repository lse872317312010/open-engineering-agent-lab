# Lan Fig. 6 source vector-geometry diagnostic

Requires the exact author/publisher CC BY 4.0 19-page PDF
[Lan et al.](https://www.mdpi.com/1996-1073/18/16/4306),
DOI 10.3390/en18164306, matching the historical Eq. 11 review pin.
No raw paper or vectors are distributed. Local NumPy and PyMuPDF
are required only for the optional benchmark. The existing reviewed
OEAL Eq. 3 q-axis pulse model is compiled unchanged.

```sh
PYTHONPATH=src:. python -m benchmarks.lan_source_fig6 \
    --source-pdf /authorized/source.pdf --out /local/fresh-output
PYTHONPATH=src:. python -m benchmarks.lan_source_fig6 \
    --source-pdf /authorized/source.pdf --out /local/fresh-output --verify-only
```

Fig. 6 on PDF page 8 includes four main vector paths with 16,213
line segments. The exact PDF identity, path count, continuity, orientation,
stroke and axis calibration are checked. Path geometry does not equal ADC
records. There are repeated x coordinates, a small reverse segment on the
Motor 2 d path, and omitted path sections; those are not silently treated
as samples. Secondary paths near the end are outside the chosen windows.
Display plateau averages use line interpolation on uniformly spaced display
coordinates in source windows, with nested windows to test sensitivity.
Sinusoidal amplitudes are half peak-to-peak of the displayed traces,
not original DFT estimates. Positive zero crossings estimate displayed
frequency only, not actual sample or excitation clock. The marked 200/100
Hz commands remain the Eq. 3 inputs. The six visible positive q pulse
lobes are grouped by their time order and averaged as a visible peak
surrogate. q pulse display width cannot establish 100 or 200 microseconds,
PWM/ADC timing or filtered peak.

The primary ±0.75 PDF-point interval permits the full stroke radius
(up to 0.519 point) and additional calibration/thickness allowance.
The ±1.0 and ±1.5 point branches disclose wider sensitivity; these are
conditional engineering bounds, not statistical confidence intervals or
guarantees about hidden data. Table 2 R falls inside both visible
plateau-derived intervals. Under the equal-voltage, ideal-RL assumption,
the Motor 1 Ld interval does not include the reported result at the
primary width, while Motor 2 does. Actual injection amplitudes are not
published. The required voltage-amplitude ratio under reported R/Ld is
also computed, not asserted measured.

The generic Sec. 2.2 pulse width (100 microseconds) and experimental
Sec. 2.3 width (200 microseconds) are distinct. Both are evaluated using
the original compiled Eq. 3 and an independent arithmetic reference,
with a nonpositive denominator rejected before compilation. On the primary
bound the experimental-width visible peak estimates do not include
the reported Lq for either motor, but the wider intervals can alter
that conclusion. A generic-width interval near a rounded reported value
is not an exclusion with metrological confidence. Effective-duration
and delta-I values are conditional inverse consistency checks, not
reconstructed actuator timing. Actual source filtering and averaging
inputs are unknown: no claim of source error, exact source numerical
reproduction, hardware reproduction, or native closed-loop admission.
