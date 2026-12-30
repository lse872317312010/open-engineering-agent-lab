# Private OLTEM source-profile fingerprint projection

Operator-local only. Uses exactly the reviewed Wave47 result and receipt, and
canonical benchmark/parser bytes. Does not access source PDF, images, raw CSV,
prior trace or author network. It exposes only the three inferred IDs, lengths,
finite variant/ranking margins and context MSE. CC BY-SA 4.0 data attribution
retained. Not actual author split metadata, model reproduction or hardware.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_oltem_source_fingerprint_evidence \
  --root /authorized/local/reviewed-run --out new-local.html
OEAL_OLTEM_FINGERPRINT_EVIDENCE_ROOT=/authorized/local/reviewed-run \
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_oltem_source_fingerprint_evidence.py
```

Use `render_local_oltem_source_fingerprint(load_oltem_source_fingerprint_projection(root))`
for the existing private workbench. Never publish raw measurements or represent
ranking uniqueness under limited image-registration guards as proof of the
undisclosed original author split. The source Fig12 and Table3 are retained
separately; prior baseline MSE is contextual, with different training protocols.
