# Classic9.2 Boglietti Fig12 source temperature scales and conduction ambiguity

Boglietti et al. 2009 survey, DOI 10.1109/TIE.2008.2011622.
Exact authorized institutional PDF, 13 pages, 1,328,154 bytes,
SHA-256 `6ae2b3747513e57b13c220f65058351ff282827a772127233e70502bdc87e30c`.
Preserve prior Fig4 and related Mejuto rotor discretization evidence.
This is distinct original Fig12 (PDF p9, printed p878): two
lamination temperature **predictions**, windings at same current
density. Not measurements or exact original FEA reconstruction.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_boglietti_fig12_lamination \
 --pdf /absolute/source.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_BOGLIETTI_FIG12_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_boglietti_fig12_lamination.py
```

Exact authorized PDF/native RK4 pinned; Pillow/Poppler optional only
for actual source. Exclusive staged output, no overwrite. No original
field image, contour raster or raw data redistributed.

The two panels use the same RGB palette but **different Kelvin
labels**. 230dpi, source crop (950,0)-(1950,1300), left colorbar
x60/y243..870, right x542/y246..870. 20 discrete palette bins,
integer printed boundaries separate for each design; sample median
5x5 color inside each palette band. Match nearest RGB only if
distance <=35 RGB units; excludes black outlines and ambiguous
compression pixels. Winding region contains 672/458 qualifying
top-red pixels (left/right), so hottest visible printed color
intervals [439,442]K and [419,422]K respectively. Not exact peak
nodal values, nor temperature measurement. Left minus right
[17,23]K, the equal-palette mistaken comparison would give zero.

Local upper-centerline y260 temperature bins [373,376]K and
[367,371]K. Hottest-visible minus local upper-reference
left [63,69]K and right [48,55]K; relative difference [8,21]K.
Reference is a local plotted material point, NOT coolant or actual
boundary. Same winding current density does **not** imply equal
total copper loss: unknown copper volume, length, conductivity,
temperature-resistivity and boundary conditions. For illustrative
right/left total-power ratios .7/1/1.3, local rise per power ratio
would be [.99379,1.24717]/[.69565,.87302]/[.53512,.67155].
The first spans 1; none is an identified thermal resistance or
actual source power. The two relative widths do not identify
absolute copper cross-sectional areas or actual losses.

A separate conditional 1-D conduction diagnostic uses source raster
widths only **above windings**, y260..620, not full geometry or
winding heat-source distribution. Width is the contiguous saturated
material region per integer y, x175..420 or 645..825, visible
left232→192px/right164→135px. These are display pixels, not physical
millimeters. Constant k and axial depth, no internal heat generation
within this slice and no lateral heat flux are declared assumptions;
unknown actual 2D heat spreading not solved. Relative series
resistance ∝ integral(dy/width); overall resistance normalized to
1 so no W, W/K, material property or physical heat flux inferred.
Two endpoint centerline color bins at y260,620 calibrate each
design's fixed local temperatures; six interior stations
320/380/430/480/530/580 held (not independent physical experiment).
Centerline 5x5 patch color bins, ±2px width sensitivity and both
endpoint temperature bounds give conditional arithmetic envelope.
Independent cumulative-series solution of temperature versus relative
resistance compared to native RK4 normalized resistor-chain
relaxation (arbitrary capacities 1, normalized time 12; no physical
thermal time constant). Two grids .01/.005 normalized time, 7,200
total steps. Fine finite relaxation differs from analytic steady
by 2.84e−7 and3.61e−7K; normalized residual 3.93e−7 and5.00e−7,
not zero, disclose incomplete numerical settling.

Both width-shaped envelope **6/6** per design and uniform-width
alternative **6/6** per design overlap held source color bins;
therefore the display cannot identify the assumed 1-D model or
prove an improvement from taper. Endpoint-midpoint shape predictions
5/6 each; retain left y530 (379.99558 vs [380,384]K, tiny miss
well below palette resolution) and right y320 (370.47238 vs
[371,374]K). No assertion of physical model failure from these
graph resolution misses. No fit to held interior. Unknown original
k, geometry depth, losses, true BC, raw fields remain blockers.

Actual complete replays initiated OPENBLAS_NUM_THREADS=1 and =9
produced identical aggregate SHA-256
`3527633a9428d88db810e15140cade7b7ea29f65702930553d0af008ad8858de`
on reviewed runtime, not guaranteed cross-platform. No author
CFD/FEA, full scientific or hardware acceptance.
