# Liu 2011 source Fig. 9/Table I series resistor boundary

Exact authorized accepted manuscript SHA e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5.
The source adds 0.414 Ω to each phase, reports nominal 0.373→0.787 Ω and estimated 0.370→0.792 Ω.
The source has no separate winding-vs-external dissipation trace. This diagnostic compares three
independent simulations (no physical switching transient): nominal winding, external resistor,
and equally increased winding resistance. Same total terminal R gives indistinguishable terminal
behavior, but separate heat attribution differs. Motor-side voltage is a deembedded ideal comparator,
not a source measurement. Native PMSM stationary hold uses synthetic midpoint command, 500 Hz PI,
sampled ideal load balancing and 300 rpm initial operating point, Iq=3.34 A; actual author gains,
voltage epoch, mechanical load and current trace are not known. Source current pulse −2A, 600 paired
samples after 24 excluded pulse periods at 12 kHz. Independent DOP853 same-input comparison and
exact steady-state Eq5/A10–13 comparison distinguish numerical execution from estimator bias.
No actual temperature, hardware acceptance or author reproduction claimed; Fig9/Table I estimates
remain distinct from our conditional test, even when terminal equivalence is exact.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_liu_series_resistor \
  --source-pdf "$OEAL_LIU_PDF" --out liu-series-resistor.json
```
