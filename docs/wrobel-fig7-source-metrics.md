# Wróbel Fig. 7 source display and prior native comparison

DOI 10.3390/en18236113, 13-page publisher CC BY 4.0 VOR, exact 4,145,391 bytes
SHA 8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997.
Printed p11 Figure 7 has original vector paths; no raster generation or raw
source redistribution. All reviewed path counts, colors, monotonic x, line
continuity and exact prior native benchmark/source/result/receipt are verified.
The source figure has separate simulation and author experimental columns;
g uses printed m_s, h and lower i use m_se, estimated shaft torque, not
an independent shaft torque sensor. The same-source zoom is not independent.

Definitions: 90%/95% of .75 pu attained and staying until nominal disturbance;
last visible excursion beyond ±5% or ±2% of .75 pu after nominal disturbance,
ending 1ms before displayed right edge. Source simulation nominal .5s load
step; experimental 1s inferred from the disturbance visually, no independent
actual load epoch. A numeric zero means no visible excursion under that
definition; a null means no bounded end under the observed support/guard.
Clipped source path gaps are not interpolated. Axis label calibration is
based on white plot boxes and separations of labeled grid lines; visible
coordinate sensitivity ±.5 and ±1.5 PDF-point apertures in both axes; reported
stroke width 2.5 is not the actual acquisition uncertainty, apertures are not
statistical confidence intervals. Positive-only torque peak avoids falsely
comparing signed extrema with source positive limits.

Source 90% single-minus-multi centers: simulation motor/load .01865/.01673 s;
experiment motor/load .03519/.04424 s; wider uncertainty crosses zero in all
four. Source approximately .1s rise advantage uses an unknown definition.
5% motor recovery simulation .06474s advantage; conditional experiment single
does not visibly leave band, multi .10964s, preserving adverse metric.
2% experiment centers favor multi .03329/.03975s, upper bounds not determined
at wider aperture. Do not infer synchronized experiment, precise settling
or author error. Startup peaks and alternate 95% or 2% definitions retained.
Experimental estimate single peak 1.77435pu full, 1.77459 zoom; lower
i zoom narrow aperture supports >1.75, wide lower 1.74529pu does not
establish that threshold. Multi estimate 1.50588 full/1.50603 zoom;
1.5pu falls in both display intervals; cannot verify strict limit.
Source simulation g single positive peak 1.59121pu, multi 1.49557pu.
Five full/zoom peak center agreements within .000240pu, same publication.

Compare only existing native 90%-stays-before-load metric with corresponding
source simulation centerline. All six completed port metrics outside even
wide source intervals; five incomplete branches (ten port metrics) remain
null, no new simulation. Old engineering MPC gains/solver not author's full
MPC. No hardware or full source numerical/scientific acceptance.

Run source-bound aggregate and exact repeat:
```sh
PYTHONPATH=src:. python -m benchmarks.wrobel_fig7_source_metrics \
  --pdf /authorized/article.pdf --prior /private/prior-root --out /private/fresh.json
# --verify-only checks repeat byte identity.
```
Optional PyMuPDF for vector source readback; private panel only verifies exact
pins and reads numerical aggregates. No raw trace, source images, network or
new canonical paper identity.
