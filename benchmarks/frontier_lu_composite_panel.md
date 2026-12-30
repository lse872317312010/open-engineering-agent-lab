# Operator-local Lu composite evidence projection

Use `tools.workbench.paper_lu_composite_evidence.load_lu_composite_projection(
result_path, result_sha, pdf_path, catalog_row)` then
`render_local_lu_composite(view)`. Canonical DOI 10.1587/elex.23.20260124,
frontier_dec30 / operator_local, exact benchmark module/path/hash,
exact compiler, paper-source, native PMSM core and source PDF are checked. Require reviewed result
`4686856268fe645407929e4b1d4836b5e1c4ef563fbc0aa5658f6fff61230368`.
Wrong/modified/linked or resealed inputs rejected.

The source final PDF is CC BY-NC-ND 4.0. Only numerical facts and
independent calculations are rendered. No source or derived figure,
source text, waveform, raw file or local path. Local original PPM
render hashes bind source page review; no image bytes are returned.

Author image-only Table I and speed/q-ripple prose remain source-only
metrics, not reproduction. Source Fig3 display intervals and conditional
bilinear band-pass model separate, 5/12 overlaps, four shared-shape
X intervals incompatible under a common ω/Ts assumption. Fig4 sign
and DC behavior, Eq1 electrical-speed double-p, Eq4 missing q input,
rated AC voltage vs assumed local cap/period, all 18 proposed native
hold branches including two rejections are retained. No original
speed-loop gains, hardware or whole-system acceptance.

```sh
OEAL_LU_COMPOSITE_RESULT=/local/result.json \
OEAL_LU_COMPOSITE_PDF=/authorized/article.pdf PYTHONPATH=src:.:tests \
python -m unittest tests.test_paper_lu_composite_evidence
```

Operator-local exact artifact tests skip explicitly if absent; guard
tests still execute. No common renderer/catalog changes in this patch.
