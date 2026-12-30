# Jiang source Fig. 13 and Fig. 15 diagnostic

The authorized local PDF must match the exact CC BY 4.0 publisher copy of
[Jiang et al. (2025)](https://www.mdpi.com/2075-1702/13/11/995),
DOI 10.3390/machines13110995. No PDF or embedded image is distributed.
An 18-page PDF version with article pagination and exact SHA is used; the
publisher HTML page count differs. Poppler `pdfimages` extracts exact
embedded RGB rasters from pages 13 and 15. Pillow and NumPy are required.

```sh
PYTHONPATH=src:. python -m benchmarks.jiang_source_ink \
    --source-pdf /authorized/source.pdf --out /local/fresh-output
PYTHONPATH=src:. python -m benchmarks.jiang_source_ink \
    --source-pdf /authorized/source.pdf --out /local/fresh-output --verify-only
```

Fig. 13: source event times 2.1 and 4.6 s; inspect deliberately separated
steady display windows, not exact activation timing. The red d-current
and d/q forecast-error trace ink is bounded with three color thresholds and
three pixels of manual calibration/thickness uncertainty. This is a
visible-ink envelope, not the actual maximum or a sample histogram,
not measured settling or source Eq. 13 averaging. q tracking is not
digitized because the blue reference occludes the red measurement.
Source legend/inset and axes are excluded by spatial masks. No raw clock
or generator is recoverable. The complete method reduces visible offsets,
but d forecast-error full-stage visible span need not improve monotonically.

Fig. 15: source claims 47 to 119 N m load at 370 rpm, 2 kHz. On the
improved-method plot, d-current, visible q-current and reference ink are
examined in disjoint before/after windows. The red d reference is not
the q measurement: only the yellow positive-current area is digitized.
Visible yellow ink is incomplete in some columns; no interpolated hidden
values. At post-load steady display, the conservative visible q peak
lower bound exceeds 17 A, the printed rated-current value. The
17 sqrt(2) A equivalent if rated value is RMS falls inside its visible
peak uncertainty interval; no actual rating overload or physical limit
is asserted. This is new source evidence for the unresolved current
convention highlighted by the earlier conditional headroom witness.

The existing OEAL amplitude-invariant PMSM torque primitive is evaluated
at the Cartesian corners of the independent visible d/q ink envelopes,
and compared with a separate bilinear expression using the source Table 1
parameters. Corner values are not simultaneous measured samples, are
not a measured torque envelope, and cannot establish exact original load,
loss, speed or current-loop reproduction. No scientific, full numerical
reproduction, native closed-loop, or independent hardware claim is made.
