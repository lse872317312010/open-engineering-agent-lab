# Xiang inverter nonlinearity source-figure audit

Fuyuan Xiang, Zitong Zhou, Zuo Wang, *Online Parameter Identification for
Sensorless PMSM Drives with Inverter Nonlinearity Compensation*, Electronics
2026, 15(12), 2722, 19 June 2026.
[DOI 10.3390/electronics15122722](https://www.mdpi.com/2079-9292/15/12/2722).

The exact publisher HTML Eq.21/22, Fig.13/14, Section 5.2 were inspected.
Separate full-size figure PNG links are pinned in the adapter. The original
experiment raw data and five-node FFNN weights are request-only; no raw
sampling points or learned weights were acquired. The two PNGs were
retrieved through the public web tool, and both returned RGBA PNGs; the
tool-returned byte SHA-256 and decoded RGB hash are separately retained.
Identical decoded RGB is acceptable even if PNG compression/metadata differs,
but such input is labelled not byte-identical. The figure files themselves
are not embedded in the repository. Source text SHA identifies a typed
transcription, not publisher PDF bytes.

Run using the two authorized local full-size figure PNG files:

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_xiang_figures fig13.png fig14.png
```

Optional Pillow is the only image decoding dependency; no new core
dependency. Exact figure dimensions and decoded RGB hashes are checked
before numerical analysis. No source file mutation, no external calls.

## What the figure supports

Fig.13, standstill steady d-axis voltage versus current, 20 groups (14 inside
and six outside the dashed region per source text). The six outer red
markers are separately resolved; the central red markers overlap and
cannot safely provide all 14 individual coordinates. Their centroids are
converted via plotting frame x106..976 px, i −3..+3 A; y24..599 px,
u +3..−3 V. Dashed region boundary markers are included as the innermost
outer points. The three positive and three sign-mirrored negative points
are kept separate; Eq.22 average adjacent slopes and mean residual yield
R and U_dead. OEAL algorithm compiler evaluates Eq.22 arithmetic, against
independent direct slope arithmetic. This is not a fitted motor model.

- Positive: R=0.764821 Ω; U_dead=1.396308 V; conservative ±2-pixel
  independent endpoint and axis-full-span interval for slope 0.666539–0.873574 Ω.
- Negative mirrored: R=0.772478 Ω; U_dead=1.371658 V; corresponding
  interval 0.673808–0.881656 Ω.
- Figure 14(a) blue measured-voltage-error curve at the four in-domain
  outer currents (±0.616/±1.113 A) differs from the Fig.13 Eq.21
  decomposition by at most 19.374 mV at displayed raster resolution.
  These are points on a visible plotted curve, not new measured samples
  or exact held-out raw coordinates. The ±2 A outer centers lie slightly
  outside the rendered common domain and are not extrapolated.
- Section 5.2's later **nominal** resistance is 2 Ω, inferable from 3.340 Ω
  and 67% error (also Table 1 simulation nominal). Substituting this value
  in the static Fig.13 decomposition gives at least 0.7606 V disagreement
  with the corresponding four Fig.14(a) visible curve points, and reverses
  the high-current error sign near ±2 A. The nominal value is excluded
  from both simple pixel slope intervals. This flags unresolved experiment
  condition/scale/definition, not an accusation that the paper is wrong
  or that firmware used a wrong value.
- Figure 14(b) red residual pixels in the full right plot except legend
  span y123..169. Axis zero 146.5 px, 516 px/V gives maximum visible
  magnitude 0.045543 V; conservative ±3px combined reading uncertainty
  and axis-span ±2px yield 0.039423–0.051758 V. Source claim <0.05 V
  is visually consistent, **not strictly certified** by this raster.

No attempt is made to reconstruct missing exact training data or reuse a
digitized surrogate as author FFNN. No independent control-loop/hardware
experiment is performed. Prior DFT sign, observer alignment, dead-time
and parameter-identifiability failures remain untouched. The four
scientific acceptance gates remain not evaluated for this component.
