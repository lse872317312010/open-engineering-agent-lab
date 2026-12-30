# Lisiński operator-local result projection

Use `load_lisinski_mppc_projection(result_path, result_sha, source_pdf, catalog_row)`
and `render_local_lisinski_mppc(projection)` with an exact separately reviewed
result hash, matching frontier catalog entrypoint and direct publisher VOR PDF.
The read-only adapter verifies all identities and key aggregate relations;
it does not run a model or decode the PDF. The private panel separates strict,
sequential and native continuous hold Jacobians, normalization, 18 conditional
native PVVS branches, and original paper experimental Table 5. Original
position sweep, FGM code, observer, author normalization and timing, independent
hardware are not confirmed; no raw charts or artificial traces.

Focused actual tests:
```sh
OEAL_LISINSKI_PDF=/absolute/article.pdf \
OEAL_LISINSKI_RESULT=/absolute/result.json \
PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_lisinski_mppc_evidence.py
```
