# Wallscheid/Böcker classic 9.1: source error-distribution consistency

DOI 10.1109/TEC.2015.2473673. Exact 2015 online/2016 journal author
manuscript SHA256 `4f4ac5ba2c9c5b22d7607039f34188729837f42bd90939309a33fd998c294006`.
Recovered from the authorized local source archive. This uses original
Fig.5/6 FTP75 and Fig.7/8 heavy-duty display evidence, not another
synthetic thermal run and not the later 52kW data set.

Install NumPy and optional PyMuPDF, with the exact PDF provided locally:

```sh
PYTHONPATH=src:. python -m benchmarks.classic_wallscheid_histogram --source-pdf "$OEAL_WALLSCHEID_PDF" --out histogram-result.json
OEAL_WALLSCHEID_PDF=/authorized/exact.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_wallscheid_histogram.py -v
```

Calibrate histogram axes visually at 200dpi then extract vector bar
rectangles (dark blue fills) and orange deviation path line segments from
PDF pages 8/9. Relative height weights are normalized only over displayed
bars. Bin support is half median center spacing plus ±2px horizontal
registration; ±1px height per bar is an independent box. Fractional mean
extrema computed by monotone weighted-sign bisection; this explicitly
tests binning and axis uncertainty without treating pixels as sensors.
Compare signed x-weighted path area and absolute x-weighted path area
(backtracking path segments), plus ±2px vertical registration. No claim
of matching discrete original sample clock, exact instrument error or
unseen tail probabilities. Plot artifacts and paired temperatures are not
exported; only aggregate results.

FTP75: all four histograms have 25 bars, displayed masses about
1.003–1.007. PM histogram center-weighted mean −0.928°C, interval
[−1.084,−0.772]°C, conflicts with annotated deviation bias +0.57°C.
Orange path independently gives positive mean ~+0.446°C, interval
[+0.076,+0.817]°C. Stator teeth histogram +0.434°C, interval
[+0.247,+0.621]°C, does not include annotated +0.79°C although the path
mean +0.764°C does. Yoke and winding histograms bracket their biases.
The PM opposite-sign result is robust to these bounds, but raw samples,
the exact histogram error convention, possible panel provenance or
typesetting mismatch remain unknown; this is a source consistency
question, not attribution of author error. Do not fit losses to reconcile
the two incompatible displayed statistics.

Heavy-duty panels are a separate comparison. PM extracted displayed mass
~0.901 is incomplete, so its normalized moment only describes observed
bars and must not be substituted for an unconditional bias. Other panels
have approximately unit mass and broad overlapping conditional intervals.
No precise original waveform, loss LUT or hardware/scientific admission
is inferred from these display checks.
