# Liu 2011 Fig10 cooling fraction and unknown-asymptote source check

Exact authorized institutional accepted manuscript [DOI 10.1109/TIE.2010.2054055](https://doi.org/10.1109/TIE.2010.2054055),
12 pages, 2,178,487 bytes, SHA256
e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5.
No raw source PDF, plot/raster or chart trace redistributed; no redistribution
license assumed. Fig10 original source p8 reports three separate parameter
estimation runs: initial, after heater 20 minutes, then heater and motor
switched off for 9 minutes natural cooling and restarted. The x axis
0–25 s in each waveform is local estimator display time, not elapsed
heating trajectory. Three marked values per parameter are selected at
different local times; not simultaneous thermometry or steady-state means.

Visible data-tip values:
R [.3659,.4638,.4017] Ω, flux [78.57,76.85,78.16] mWb,
estimated Ld [3.661,3.747,3.959] mH. Prose separately rounds
R [.366,.464,.402] Ω, flux [78.6,76.9,78.2] mWb. Original raster page8
at 3 px/PDF point, nine manually reviewed filled square marker
neighborhoods, independent ±3 pixel marker/tick calibration. All nine
display intervals contain transcribed numeric data-tip values.
Separate text rounding half-last digit bounds and conservative plotted
geometry; neither is uncertainty in raw measurements or true temperature.

For an explicit first-order response returning to the initial baseline,
q=(y29−y0)/(y20−y0)=exp(−9/τ). Evaluate worst corners of each independent
box; if heating change could cross zero, q unresolved; if not 0<q<1,
no admissible positive baseline-fixed τ. Data tips qR=.36466–.36670,
qflux=.23256–.24419 nonoverlap, apparent τR=8.922–8.971 min and
τflux=6.170–6.384 min. Coarser prose rounding also nonoverlap
(qR .35714–.37755 vs qflux .17647–.29412). But graphical boxes allow
qR .21687–.50602 and qflux .13043–.33913, overlapping. Do not equate
printing precision with measurement precision. Ld estimator's q
3.425–3.506 (>1 even under graphical allowance), incompatible with
simple initial-baseline relaxation; source explicitly attributes
estimated Ld variation primarily to flux change in EqA13. No physical
inductance or rotor temperature inferred.

Constructive counter-witness: initial baseline not demonstrated to
be the final asymptote. A single illustrative τ=8 min with different
unknown asymptotes per estimated parameter reproduces all three
cooling endpoints exactly; asymptotes .37185Ω,78.78974mWb,4.06091mH.
Not a fit to an actual dynamic record. A common normalized factor
under fixed initial baseline with equal weights on R and flux
leaves prediction residuals −.006232Ω and −.109484mWb at rounded
data-tip centers. Two baseline-fixed apparent rates and one common
free-asymptote normalized state independently integrated with
OEAL RK4 (900×.01 min), exact exponential reference error <2.0e−14,
endpoint reconstructed error ≤1.5e−14 in original reported units.
No new physical temperature model or persistent cooling service.

Conclusion limited to **three estimated parameter values**:
fixed-baseline one-factor assumption inconsistent with printed
centers/rounding, but source image allowance and unknown asymptote
prevent actual thermal model identification. No measured room,
stator or rotor temperature, heater power, active material coefficient,
restart estimator transient record or author raw data; no physical
time constant or cooling efficiency asserted. Distinct from earlier
Fig5/6 error curves, Fig7 pulse, Fig9 series resistor source evidence.
No full scientific/hardware acceptance.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_liu_fig10_cooling --source-pdf /authorized/paper.pdf --out /fresh/result.json
OEAL_LIU_PDF=/authorized/paper.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_liu_fig10_cooling.py
```

Optional PyMuPDF only for original source marker geometry. Normalized
native equation and interval tests run in minimal environment without SciPy.
No network.
