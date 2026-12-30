# Cui harmonic-window private aggregate panel

Exact reviewed DOI, operator-local catalog entrypoint, code SHA, result SHA,
PDF bytes, and four source RGB hashes are bound. The 18,474,168-byte PDF is
larger than generic aggregate size allowance; loader uses its separate exact
byte length and SHA guard and rejects symlink/escaped source paths. Generic
small aggregate guard is unchanged. No PDF decoding, original or modified
source image, raw waveform, source path or fabricated trajectory is rendered.

The panel keeps the Eq21 Gaussian exponent vs Fig.6 bell display, Fig.21
six bars/nominal harmonic frequency and before seventh ratio uncertainty,
Fig.22–23 visible red extrema versus narrative, source 1 Hz telemetry
alias witness and contradictory physical/simulation statement. It separates
20 causal conditional harmonic cases/40 compiler probes from source displays,
and four conditional native held-voltage cases/14,400 substeps. No measured
raw FFT, author gains/ADC clock, iron loss, closed loop or hardware claim.

Use `load_cui_harmonics_projection(result_path,result_sha,pdf_path,catalog_row)`
and `render_local_cui_harmonics(projection)`. Root owns renderer/catalog wiring.

```sh
OEAL_CUI_RESULT=/authorized/result.json OEAL_CUI_PDF=/authorized/article.pdf PYTHONPATH=src:.:tests python -m unittest test_paper_cui_harmonics_evidence
```

Five focused standard and minimal tests include canonical/duplicate JSON,
wrong DOI/code/result identity, reseal, linked files, wrong PDF and complete
aggregate rendering. No shared files modified.
