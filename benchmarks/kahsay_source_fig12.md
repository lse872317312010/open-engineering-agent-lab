# Kahsay DOB Fig. 12 experimental display: speed and torque stress

Requires the exact authorized 24-page CC BY 4.0 publisher PDF
[Kahsay et al.](https://www.mdpi.com/1996-1073/18/8/1914),
DOI 10.3390/en18081914. All four embedded page-20 RGB rasters are
identity-checked. NumPy, optional Pillow and local Poppler pdfimages
are required for the source benchmark. No original PDF or plot image
is included.

```sh
PYTHONPATH=src:. python -m benchmarks.kahsay_source_fig12 \
    --source-pdf /authorized/source.pdf --out /local/fresh-output
PYTHONPATH=src:. python -m benchmarks.kahsay_source_fig12 \
    --source-pdf /authorized/source.pdf --out /local/fresh-output --verify-only
```

The original experiment is a DC motor/generator with elastic shaft,
not the implementation of a PMSM controller. Four plot legend
conditions are 1, 2, 3 and 4 times nominal load time constant. The
existing OEAL source-normalized two-inertia benchmark constants
(T1, Tc, Ts and first three T2 values) are checked against Table 6.
No new observer or guessed gains are introduced.

The startup and negative speed reversal torque-ink extrema are
measured separately for each color, three thresholds and independent
±2 pixel axis/trace bounds. The visible reversal magnitude is larger
than startup; this is not a physical peak limit. The 4x shaft curve
reaches the lower plot boundary and is marked censored. Source prose
mentions approximate startup peaks; they are not a statement of
whole-cycle worst magnitude. The source describes shaft estimates,
and the reported instrumentation does not establish independent
shaft-torque sensor evidence. Never interpret those curves as
independently measured physical torque.

Early and late threshold-crossing bands are obtained separately
from the motor/load speed panels, excluding inset and axis label ink.
Missing/occluded threshold colors are explicitly unreadable, not
filled in. For 4x versus 1x comparisons on the same panel, common
time-axis origin cancels; intervals retain axis-scale and both
trace localization errors. Absolute time bands can overlap even
when the same-panel relative contrast is ordered. This is visible
crossing order, not settling time, exact control timing or physical
repeatability. No raw clock, synchronized torque/speed samples,
power, saturation or independent hardware acceptance is established.
