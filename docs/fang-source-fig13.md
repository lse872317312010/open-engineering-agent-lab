# Fang fixed24 Fig.13 original experimental display comparison

Exact authorized publisher PDF DOI 10.3390/en17112649, SHA256
99947b7365d43dd235a6b51851acd031b167ff2a7843716eeda329625149ebaf.
Requires Poppler pdfimages, Pillow, and full existing OEAL scientific
dependencies for source run. No PDF or raster redistributed.
```sh
PYTHONPATH=src:. python -m benchmarks.fang_source_fig13 --pdf /authorized/source.pdf --output /local/result.json
OEAL_FANG_PDF=/authorized/source.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_fang_source_fig13.py
```

Fig.13(a,b,c,d) maps respectively P3/P1 at gamma_L=2, P3/P1 at gamma_L=2.5.
Use 0.2A nominal reference step at 1ms, 100us clock, original paper
Table2 P1/P3 gains. Source upper and lower two-panel images extracted from
page14. Blue measured-current visible local ink, no reconstruction of
underlying sample stream. 40 nominal post-step tick centers; exclude seven
columns in each panel covering the legend swatch x range (regardless of
whether swatch y would overlap waveform). ±2px local horizontal and
vertical padding, ±1px y-axis anchor tolerance; wide transition/multiple
stroke intervals retained, not assigned to one source branch. Compare
native tick j to display midpoint of nominal hold j, no fitted time shift;
separate ±3px offset sensitivity, not chosen to maximize match.
Source crest and tail extrema are only extrema of retained column boxes,
not global peak or sensor uncertainty.

The existing ab4_fang.run conditional compiled/controller + native
PMSM fixed-speed fixture is replayed (100us, R1.6Ω, L9mH, flux .006Wb,
500 electrical rad/s, 100V bus, controller-only L mismatch, old issued
voltage and stationary hold). Its independently derived complex affine
state recurrence verifies every tick; no new solver or author parameters
inferred. Pre-run / reference alignment and prior native PI reference
case remain as in that benchmark. Those existing assumptions are not
necessarily original hardware conditions; raw author PWM, observer input
timing, precise clock and saturation remain unavailable.

At nominal alignment 20/33,31/33,13/33,28/33 source boxes contain the
native current for P3/2, P1/2, P3/2.5, P1/2.5. Native physical radii
all <1 in the conditional model. In particular P3/2.5 source visible
tail columns (j>=30) show a guaranteed current-reference excursion
>=.342A under nominal display calibration, >=.199A under both ±3px
alternative offsets. Native corresponding max error .017737A, radius
.98591; conditional model does not reproduce that source oscillation.
Keeping P3/2.5 failure is essential. It neither proves mathematical
instability of original hardware nor author error. No new claim of
full scientific or independent hardware acceptance.
