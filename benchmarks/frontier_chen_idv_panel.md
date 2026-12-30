# Operator-local Chen IDV-IMPVC evidence projection

Call `tools.workbench.paper_chen_idv_evidence.load_chen_idv_projection(
result_path, result_sha, pdf_path, catalog_row)`, then
`render_local_chen_idv(view)`. Require canonical DOI
10.3390/act15090495, operator-local policy, frontier_dec30 cohort, exact
benchmark module/path/code SHA and native PMSM core. Exact canonical
result SHA `bb623ebd0dddfafb31406e5b2638ea91c1438943559a689ae6e316e81d9ee8ee`.
The source 9,401,737-byte PDF is checked via an exact-size,
unlinked-path, bounded 1 MiB streaming SHA-256 check. Generic resource
guards unchanged. Wrong, linked, altered or resealed inputs rejected.
No source raw images, waves, files, arbitrary local paths or author code
included.

Projection separates source simulation Table3 from hardware Table4,
source Eq14 surrogate from actual mean-vector cost, 54 feasible adverse
cases from outside-circle points, 1440 literal atan wrong sectors,
fixed-speed approximation from missing increment term, physical
listed vs coalesced dwells from actual transistor switching, and
native source-condition hold order vs source PWM sequence.
No author AFFRLS/full closed-loop/scientific/hardware acceptance.

```sh
OEAL_CHEN_IDV_RESULT=/local/result.json OEAL_CHEN_IDV_PDF=/authorized/article.pdf \
PYTHONPATH=src:.:tests python -m unittest tests.test_paper_chen_idv_evidence
```

Source tests skip explicitly if operator-local files are absent;
canonical identity guards still execute. No common renderer/catalog
change in this dedicated patch.
