# Fixed24 Motor 2 saturation MTPA: Fig14/Fig15b bounded static source audit

Exact [published Electronics 2024 13 699](https://www.mdpi.com/2079-9292/13/4/699)
DOI 10.3390/electronics13040699, PDF 17 pp, 2,373,937 B,
SHA256 bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b.
This lane is separate from Motor1 Fig8/9 identification. No original raster or raw
samples distributed. PDF page 13 visible embedded RGB figures 14 and 15b are
byte-identically decoded and pinned. Source Table1 nominal Motor2 Ld=38.1 mH,
R=6 Ω, p=3, 4 A rated, source p11 identified Ld≈32.9 mH.
Source p11 Eq14/15 fit coefficients are
a=-0.0002429,b=-0.002636,c=0.06685,d=-0.007501,e=0.2291.
Only positive q current within 4 A. Scheme1 intercept choice Lq=c, PM=e is
explicit conditional interpretation of estimated fixed parameters, not an
assertion of author's exact unreported constants; scheme2 uses Lq(q), PM=e,
scheme3 Lq(q), PM(q).

Eq20/21 stationary trajectory solved with cancellation-resistant negative root,
and fixed-current reference independently bracketed in angle. Existing OEAL
amplitude-invariant PMSM static torque function on frozen parameter values
compares against a 4097-angle grid per optimum; finite-difference derivative
checked separately. Omission of the PM slope gives a nonzero stationarity
residual on the full map. This is not a differential-inductance dynamic model.

Fig14 five selected q apertures and three separately visible color/black
dashed marks (away from labels/arrows), fixed RGB thresholds, ±4 row pixels
plus ±3 calibration allowance, 101 calculated q values per region. Overlap of
horizontal id intervals is 0/15 for identified Ld and 15/15 for nominal Ld.
This supports only the nominal-Ld interpretation **of these display features**
under assumed scheme definitions; does not prove the original program or
resolve author parameter identity.

Fig15b four interior current apertures × three schemes, ±8 horizontal pixels
and ±3 calibration/ink allowance. Compare each reference on the SAME
identified nonlinear map (Ld=32.9mH), not on its own assumed optimization
model; otherwise the three different torque models create a false comparison.
The prediction span uses center and two aperture endpoints, not an analytic
global interval guarantee. Only 1/12 displayed bands overlap for either
reference-Ld branch. Source red is visibly higher; conditional same-map
improvement is insufficient to explain the original displayed torque. Both
nominal/identified reference variants and failures retained. No author
synchronized torque/raw current data, rotor-position-dependent map,
cross-saturation, iron losses or actual gain/sensor calibration obtained.
No inference of independent measured hardware or Fig16 rotating behavior.

```sh
PYTHONPATH=src:. python -m benchmarks.mtpa_motor2_source --source-pdf /authorized/original.pdf --out /new/result.json
OEAL_MTPA_PDF=/authorized/original.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_mtpa_motor2_source.py
```

No networking; exact unlinked local PDF plus optional PyMuPDF required only
for source features. Native static optimum/negative tests run without it.
JSON includes aggregate region and computed reference summaries only, not raw
source pixels or traces. Scientific/hardware gates remain false.
