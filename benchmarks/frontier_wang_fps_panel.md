# Operator-local Wang FPS evidence projection

Load with
`tools.workbench.paper_wang_fps_evidence.load_wang_fps_projection(result_path,
result_sha, pdf_path, catalog_row)`; render via `render_local_wang_fps`.
Caller binds the canonical frontier_dec30 DOI 10.3390/act15030134, operator-local
input policy, exact `benchmarks.frontier_wang_fps` entrypoint and reviewed code
SHA. The source PDF, benchmark, native PMSM core and canonical aggregate bytes
are independently pinned. Wrong, modified and symlinked files are rejected,
including re-sealed result hashes and same-size wrong PDFs. The optional panel
has no source images, source waveforms, local paths or arbitrary user content;
source exact checks do not require re-running the benchmark or parser.

The rendered statistics distinguish Table 1 source 4 kHz measured timing from
hypothetical 10 kHz arithmetic, measured acceleration peak from position
standard deviation, conditional finite-search resolution versus literal
mutated-step failure, source proof-premise counterexamples versus actual
system stability, and eight native equilibrium voltage-port checks versus
actual sampled-current estimation. Hardware and complete paper acceptance
remain false.

Local exact result SHA:
`ecf1a0f2987a54f4c14ea30c7b8267ae771f5f90fb41a32de3d5ec176bb2a147`.

```sh
OEAL_WANG_FPS_RESULT=/local/result.json OEAL_WANG_FPS_PDF=/authorized/article.pdf \
  PYTHONPATH=src:.:tests python -m unittest tests.test_paper_wang_fps_evidence
```

Without operator-local files, the identity guard tests run and the actual
projection tests are explicitly skipped. No shared renderer/catalog changes
are included in this dedicated panel patch.
