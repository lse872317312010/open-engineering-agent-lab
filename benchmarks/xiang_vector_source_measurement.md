# Xiang Fig15–20 exact PDF vector measurement evidence

DOI 10.3390/electronics15122722, source original CC BY4 publisher PDF 21pp.
Distinct from the prior Fig13/14 source calibration and synthetic DFT studies.
Strict source importer rejects 16 controls on source pages4/7. Retain exact PDF
and unmodified extraction digests plus control offsets, and independently
compile the visually confirmed negative-exponent DFT terms as a typed note.

Fig15/16 each contain a continuous red vector path with 10,000 vertices drawn
across the 0.1s 20Hz current display. These are plotting vertices, NOT a claim
of exact author raw samples or acquisition rate. Source vector decoder pinned
PyMuPDF 1.26.6; optional dependency, no core changes. The existing OEAL
restricted compiler computes DFT terms by index for four comparison orders,
independent NumPy FFT and independent Gaussian piecewise-linear integration
on actual source x coordinate. Unobserved tail is not filled; normalization
uses displayed 0.1s. Bar fill/outline geometry independently checked. Retain
both 0.003/0.03pt coordinate uncertainty hypotheses, plus conditional bounded
unobserved tail. These are finite display-coordinate guards, not physical
measurement uncertainty or complete plot-generation uncertainty. Broader
post-compensation 5th mismatch is unresolved; do not claim certainty under
all display alternatives. The 5th-labelled bars agree numerically with the
fourth harmonic of the displayed path and not the central fifth; possible
indexing, series, processing or plotting semantics remain unresolved. The
post-compensation prose ratio is also a decimal apart from displayed bar.
Absolute and normalized harmonic reductions are separated because fundamental
increases. No waveform or path points are exported in result.

Fig17–19: first visible crossing of half the nominal reference identifies a
plot threshold, not the author algorithm enable time or measured delay.
Source reports 10kHz, 20k samples, 200Hz injection; actual displayed startup
threshold differs across plots. Terminal 1.75–2s source ink envelopes and
printed terminal values retained, not full convergence certification.
Fig20: four groups touch the top plotting boundary per panel; nonclipped maxima
after four finite horizontal exclusions are additional conditional metrics.
The reported maximum may use other windows or wrapping/exclusion; do not
attribute actual hardware spikes or author errors. Source path points are not
raw acquisition, author FFNN weights/actual state histories unavailable.

```sh
PYTHONPATH=src:. python -m benchmarks.xiang_vector_source_measurement \
 --source-pdf /authorized/source.pdf --out new-local-run
OEAL_XIANG_VECTOR_PDF=/authorized/source.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_xiang_vector_source_measurement.py
```

No invented voltage/dead-time/FFNN waveform, no native plant reproduction or
hardware acceptance. This closes an additional source-number diagnostic only.
