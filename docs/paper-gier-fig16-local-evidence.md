# Private Gier Fig16 dynamic-part evidence (separate canonical Eq13 panel)

Operator-local projection of fixed Wave34 generated result, not a new
simulation or rebuild of static Eq13 catalog. Requires trusted exact local
result.json/receipt.json, receipt SHA256
53197c02293dd78c4e1a849b886bcf79b75975f644dc2c257694cabca30e873f,
result SHA256 cc7151a90a949b9de501561ae8484b64983298df6f0b635b51ba6112072fdce8,
benchmark canonical SHA e38b648b0dd0bf5c731f93cf2c5a5ee2649f87d254428b868757fbe65b94773d.
Exact original source PDF and measured/FEM supplemental digests and
native core pins authenticated with fixed receipt/result. Canonical JSON,
source row-derived identity, phase clocks and sparse inventory,
aggregate Eq7/Eq13 identities checked without original source reload,
simulation or source rendering. Source data itself remains private.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_gier_fig16_evidence \
 --root /private/gier-fig16-reviewed-output --out /private/fresh.html
OEAL_GIER_FIG16_EVIDENCE_ROOT=/private/gier-fig16-reviewed-output PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_paper_gier_fig16_evidence.py
```

306795 actual native periods, 3 variants, 753 actual retained samples.
Four sample-dot plots shaded averaging windows; three plateaus per branch
summaries from actual full-grid accumulations, not sparse means. Source
measured-row-derived torque vs conditional FEM and estimator, coarse
step rejection and independent fine checks, no full source/hardware
claim. Explicit actual source maximal (not measured) bus, conditional
engineering PI, constant observed speed and measured R endpoints with
conditional linear interpolation. Distinguish prior Fig19/20 missing
dynamic applied-voltage and original transient waveform. No original
PDF/images, raw source archive, private paths, script, interpolated or
invented author traces embedded. Keep rendered HTML local.
Fragment `render_local_gier_fig16(load_gier_fig16_projection(root))`;
existing static Eq13 renderer/catalog unaffected.
