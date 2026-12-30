# Operator-local Wang 2DOF RST Fig14/15 evidence

Read-only projection of the actual reviewed Wave32 result for fixed24
DOI10.1631/FITEE.1601390. Required trusted receipt SHA256
215190fc2c88e06cc10605d1b17935bb85e01643f92aab5305120382d72510ac
and exact result SHA256 c13941f3bff621aa5876ece553aee8bd90945bcecc602284e8c1d49b481927b8
(5,544,132 bytes, fixed size; explicit dedicated bound rather than generic
4 MiB evidence limit). Original PDF SHA97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d,
benchmark code SHA c5ae99003f01cd5b93e1dfd552dec3329cce9e2a21b03ace8c9b924ab8ab52a5,
native core pins and canonical JSON validated. Exact source identity,
scope, clock/reference, 8×1000 retained rows and independent metric
recomputation verified without running simulation or rendering source PDF.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_wang_rst_fig15_evidence \
 --root /private/wang-rst-reviewed-output --out /private/fresh.html
OEAL_WANG_RST_EVIDENCE_ROOT=/private/wang-rst-reviewed-output PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_paper_wang_rst_fig15_evidence.py
```

Five plots, all actual retained cycle-start points (no interpolation,
no author waveform fabrication). Primary source four branches nominal/
biased 2DOF1/2; lower conditional bus 235V clipping and zero-memory
comparison. Table of all 20 exact-source displayed aperture comparisons
with primary and wider guard, explicit unsupported points. Source Table2
id ripple not a matching metric: original acquisition window unknown,
noise-free native full-window p-p not measured ripple. Source nominal
design p1 known, physical bus/actual controller implementation gains/
DAC calibration/clock and raw traces unknown. Conditional model only,
no independent hardware/scientific acceptance. No raw PDF/images,
source figure, JavaScript, external link or local paths embedded.
Private HTML fragment `render_local_wang_rst_fig15(load_wang_rst_fig15_projection(root))`.
No shared renderer or catalog edits.
