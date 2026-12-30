# Operator-local PVVS source and conditional evidence panel

Call
`tools.workbench.paper_lisinski_pvvs_evidence.load_lisinski_pvvs_projection(result_path,
result_sha, pdf_path, catalog_row)` then `render_local_lisinski_pvvs(view)`.
The row must bind canonical DOI 10.3390/electronics15173814, operator-local
policy, frontier_dec30 cohort, exact benchmark module/path/code SHA.
The operator-local result SHA
`70b06cacbe5871e009d073544b46b83ef548516cea675cf29c2486037c4c604b`
and exact generated benchmark/native PMSM code bytes are verified.
The 23,780,557-byte reviewed PDF exceeds generic artifact size limits;
this dedicated loader checks the exact size, no linked path, PDF header,
and streams at most 1 MiB chunks into the reviewed SHA-256. Generic guards
are not changed. No raw PDF/text/image, local paths or source measurements
appear in the projection.

Source Table 3/4/5 statistics preserve author column order, source period and
measurements. They are separate from generated candidate geometry and native
branch outcomes. All 24 conditional cases show actual terminal current bias,
ripple, timing branch, mismatch gain branch and independent reference error;
low ripple is not zero tracking error. The source early rho_q missing speed
term remains a source equation discrepancy, not a hardware instability claim.
No original complete controller, PCB/PWM or hardware acceptance.

```sh
OEAL_LISINSKI_PVVS_RESULT=/local/result.json \
OEAL_LISINSKI_PVVS_PDF=/authorized/article.pdf PYTHONPATH=src:.:tests \
python -m unittest tests.test_paper_lisinski_pvvs_evidence
```

Actual source tests are explicitly skipped when operator-local files are
absent, leaving canonical identity guard tests active. No shared renderer
or catalog changes in this standalone patch.
