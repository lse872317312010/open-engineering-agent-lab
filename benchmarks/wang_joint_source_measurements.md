# Wang joint ADRC original published measurements, source arithmetic and display

[Wang, Fang and Xu, 2025, Applied Sciences, DOI 10.3390/app15105476](https://www.mdpi.com/2076-3417/15/10/5476).
The exact publicly accessible CC BY 4.0 publisher PDF has 23 pages,
2,514,866 bytes, SHA-256
`de2f04daa960b3a85a9953b94a7393f2303a94ce10e7915e4e51335b6d27bc57`.
The paper says raw measurements are available on request. No author contact
or code execution, raw measurements, original gain values, sensor processing
or exact metric windows. Prior OEAL native joint-controller experiments remain
conditional and are not repeated or upgraded here.

The new gate independently verifies displayed source measurements, not the
raw acquisition. Extract the six original embedded chart rasters using
Poppler pdfimages, pin their grayscale pixel identity, and retain the source
extrema under brightness thresholds 32/64/96, variable grid rejection radius,
independent axis and ink uncertainty of 2 and 4 pixels (18 variants per panel).
Grid removal excludes horizontal grid rows or dotted grid rows/columns, and
does not fill missing trace ink. These intervals are calibration/visible-ink
sensitivity, not uncertainty of the hardware or guaranteed continuous-time
extrema. Figure 14 and 17 angle plots show different x windows; compare
displayed half-peak-to-peak spans, not RMS, absolute peak or a synchronized
difference. Fig. 14 half-span FOC 22.393–24.599 arcsec, ADRC 9.184–10.059;
Fig. 17 FOC 28.293–30.806, ADRC 13.266–14.396. Visible conditional residual
ratios 37.34–44.92% and 43.06–50.88%. Asymmetry and source window differences
remain explicit. No full numerical reproduction claim.

Fig. 15(a/c) use a central flat-speed aperture, approximately 0.6–1.65 s,
not the Table 3 deceleration window. ADRC display peak 311.64–316.30 mm/s,
trough 282.92–290.49 mm/s. Caption and text describe 300 mm/s; Table 3
ADRC speed cell instead prints 400 mm/s. The ink supports a 300-ish displayed
plateau but cannot identify commanded speed, actual synchronized condition,
or exact reduction. Matched-source condition remains unverified.

Recompute all six residual and reduction ratios directly from printed Tables
2 and 3, with half-last-digit intervals. Preserve the source summary ratios
as a separate observation. Of six summary metrics only angle at 50 mm/s can
overlap a listed residual ratio under that rounding assumption. Interpreting
the summary as percent reduction instead makes joint speed match an interval,
not the other five. This does not establish author error: the summary may
derive from another undisclosed condition or window. Do not silently change
the printed speed or ratio claims. Evidence is source-only; no new simulation
or hardware admission. The exact source and charts remain local.

```sh
PYTHONPATH=src:. python -m benchmarks.wang_joint_source_measurements \
  --source-pdf /authorized/local/paper.pdf --out outputs/wang-joint-display
OEAL_WANG_JOINT_SOURCE_PDF=/authorized/local/paper.pdf \
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_wang_joint_source_measurements.py -v
```
