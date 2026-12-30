# Private numerical-only Kovbasa GaN dead-time evidence

Use `load_kovbasa_gan_projection(result_path, result_sha, pdf_path,
catalog_row)`, then `render_local_kovbasa_gan(view)`.
Requires exact reviewed local PDF, canonical operator-local catalog row,
result and source/benchmark/compiler/transform pins. The loader does not
rerun the benchmark. It validates derived held-out arithmetic against
the exact source aggregate and preserves source Table1's unspecified
trace provenance versus Table2's explicit experimental statistics.
Ri is a current-derived transfer voltage proxy, not independent sensed
inverter output. Both induction motors and synthetic sign/epoch guards
are clearly distinguished from any PMSM application. The projection
shows all 12 holdout rows and 84 sign/epoch cases, including adverse
cases, no raw data, source figures, paths or fabricated waveforms.
No original induction motor dynamic or PMSM hardware/physical acceptance.

```sh
OEAL_KOVBASA_GAN_PDF=/authorized/article.pdf \
OEAL_KOVBASA_GAN_RESULT=/local/result.json \
PYTHONPATH=src:.:tests python -m unittest \
  tests.test_frontier_kovbasa_gan_deadtime tests.test_paper_kovbasa_gan_evidence
```
Exact local actual tests are explicitly skipped without source/result.
Publication guards remain tested independently.
