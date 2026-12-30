# Liu 2011: original Fig. 5 and 6 injection-error curves

DOI 10.1109/TIE.2010.2054055, exact institutional accepted manuscript
SHA-256 `e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5`.
The authorized local PDF is required; the document and image extracts
are not redistributed. PyMuPDF is imported only after hash validation.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_liu_error_fig56 \\
  --source-pdf "$OEAL_LIU_PDF" --out liu-error-fig56.json
OEAL_LIU_PDF="$OEAL_LIU_PDF" PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_liu_error_fig56.py
```

Classic 3.2 already checks Eq. (5), Appendix A.7–13 and Fig. 7 pulse
timing, native PMSM dynamics and synthetic identification. This separate
diagnostic uses the **original** Fig. 5 analytical curve and Fig. 6
experimental marker geometry. Source page 6 gives distinct q currents
3.46/3.34 A, baseline flux 77.6 mWb, Ld=3.24 mH and four illustrative
parameter-change cases. The measured Fig. 6 baseline is 78.4 mWb from
the alternative measurement/estimator procedure, not asserted to be
the Fig. 5 simulation. Its q currents, induced local flux and
inductance variation are unknown.

The original source pages are rasterized at three pixels/PDF point.
Sixteen visually reviewed magnitude features on the upper two Fig. 5
curves use ±5 pixel horizontal and vertical display intervals.
Adjoining strokes are kept in a single box. The two low curves are
not force-separated. The exact printed Eq. (6) overlaps 16/16 boxes,
while Eq. (7)'s equal-q approximation overlaps 4/14 nonzero windows;
two zero-containing windows are singular and excluded from the
approximation comparison. In Eq. (6), the actual distinct q currents
in Fig. 5 keep the denominator nonzero through the mathematical
zero-injection limit. This does not imply that an actual zero
injection is identifiable or admitted by the OEAL generated model.

All thirteen visible Fig. 6 marker centers (no marker at id=0) are
checked in their selected pixel neighborhoods and ±5 pixel vertical
boxes; interpolation along connecting lines is not a measurement.
The four Fig. 5 illustrative Eq. (6) cases overlap 5/13, 3/13, 3/13 and
3/13 measured-marker intervals respectively using nominal id. They are
illustrative hypotheses, **not** a fit or an experimental reproduction;
the non-overlapping markers do not establish paper error. The
source measured -2 A interval 0–0.978% is separated from +2 A
(7.01–8.64%), corroborating negative-pulse preference under these
reported conditions. The small-error -2, -2.5 and -3 A intervals
are not mutually distinguishable.

All 52 nonzero-injection illustrative cases are passed to the
existing OEAL generated Eq. (5) steady fixed-point model with explicit
equal-speed 100 rad/s normalization, nominal R and Fig. 5 q currents.
An independent 4×4 direct linear solve and signed Eq. (6) evaluation
verify the generated outputs; errors are recorded separately in
Wb, Ω and H. This is not measured source voltage or actual speed.

For these illustrative positive Δψ and ΔL, the exact error cancels
at id=-Δψ/ΔL≈-2.395 A; at -3 A it is ~0.31%, so the absolute error
does not globally decrease with increasing negative-current
magnitude even under constant parameters. This is a conditional
mathematical witness, not a prescription for larger negative current.
Actual admissible current, irreversible demagnetization limits,
inverter/estimator details and synchronized experimental data
remain unknown. No hardware or full scientific acceptance.

Complementary [Fig.9/Table I series-resistor study](classic-liu-series-resistor.md)
retains terminal-equivalent resistance and distinct winding heating.
