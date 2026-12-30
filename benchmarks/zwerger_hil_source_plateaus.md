# Zwerger original HIL display and arithmetic evidence

[Zwerger and Mercorelli, DOI 10.1016/j.isatra.2024.12.037](https://doi.org/10.1016/j.isatra.2024.12.037),
exact institutional [publisher PDF](https://pubdata.leuphana.de/bitstreams/8e95230d-1069-4407-b4d3-de0250bbaaac/download),
16 pages, 2,136,718 B SHA-256
`43f2043edd49095e97a75ddccaa68fbdbb6175c2348c3544040a87ce2ed8ebb6`.
CC BY 4.0, attribution T. Zwerger and P. Mercorelli. No raw-data or chart
redistribution in this experiment. Distinct from the existing reduced-EKF
recurrences and observability experiments; no synthetic observer rerun.

The source uses Typhoon HIL402. The Ld/Lq blue characteristics were measured
on a component/machine testbench before the KF study and used in HIL; red
curves are EKF estimates. Displayed current, torque and inductance curves
are not original acquired samples. Pin exact 200dpi page 9 and 10 RGB pixels.
Take visually stable common display windows 6.2–7, 9–10.5, 12.5–14,
16–16.7 s at desired torque20/50/100/150Nm. Explicit vertical apertures exclude
the original legend blocks; inspect 3 color thresholds and time shift ±2px.
Axis anchors and ink ±2px, plus sensitivity at ±4px, are calibration
guards not statistical uncertainty. Pixel coverage and aperture-edge
contacts retained; blue ink may be hidden beneath red; no fill, waveform
reconstruction or claim of synchronized samples.

At 20/50/100/150Nm primary visible guarded Ld inter-band gaps
2.677/8.166/5.756/.402µH, red-minus-blue visible center differences
−4.150/−10.308/−10.442/−6.827µH. The late small .402µH separation
is not robust to wider ±4px guard; do not infer an author error or proof of
precise agreement from it. Displayed Lq separation26.766µH at20Nm, 0 in
the later three guarded envelopes (late blue only ~79% visible columns).
The paper's "clear agreement" statement cannot establish an EKF numeric error
threshold or actual state convergence with these plots alone. 70Nm is not
a displayed torque plateau. Red actual torque visible peak-to-peak/command
guard 6.30–42.02%,12.61–27.73%,13.87–21.01%,14.49–19.43%; the final
torque reaches the upper displayed aperture boundary. Paper's 12% ripple
definition and window unspecified, so these are not directly comparable
physical metrics.

Use existing OEAL native PMSM torque Eq7 on the visible co-plot corner
ranges with prior engineering p=4, flux=.08Wb (not author parameters), and
verify independent algebra (local errors ≤1e-10Nm). All four broad visible
torque envelopes overlap this proxy, which cannot identify p/flux, synchronize
signals, or validate the actual HIL model. Conditional p4 Ψ intervals are
broad and include the prior proxy. Source actual map, voltages, gains,
raw HIL trace, clock and hardware remain unverified.

A separate literal Tables1/2 arithmetic audit evaluates the displayed
symbolic operation formulas at stated n,m,p and separately sums printed
integer cells. Table1 single decoupled multiplication total48 consistent;
addition printed41 versus formula34 (K row printed12 versus formula5).
Table2 nondecoupled multiplication printed total144, sum printed cells336,
sum formula340 (first row printed20, formula24); additions all288.
Two decoupled EKFs require double the single reported count. This is
arithmetic reconciliation of specified formulas and numbers only, not
actual processor timing or an accusation of author error. Preserve the
reported figures and keep possible missing operation-accounting convention.

```sh
PYTHONPATH=src:. python -m benchmarks.zwerger_hil_source_plateaus \
 --source-pdf /authorized/local/paper.pdf --out outputs/zwerger-hil-display
OEAL_ZWERGER_SOURCE_PDF=/authorized/local/paper.pdf \
 PYTHONPATH=src:. python -m unittest discover -s tests -p test_zwerger_hil_source_plateaus.py -v
```
