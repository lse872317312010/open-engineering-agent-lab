# Sorrentino exact operator-local projection

Use `load_sorrentino_friction_projection(result_path, result_sha, source_root, catalog_row)`
and `render_local_sorrentino_friction(projection)` with independently reviewed
exact aggregate SHA, bound catalog entrypoint and 12 local source pins.
The projection verifies source bytes, but does not decode HDF5 or execute
the benchmark. It displays aggregate chunk/clock, signed gear ratio and
speed, global/chunk current filtering, nonlinear friction branches and
adverse fractional-power/port tests. No measured joint-load truth, original
PINN, author robot closed loop or independent hardware acceptance. No raw
waveform arrays or author code.

```sh
OEAL_SORRENTINO_ROOT=/absolute/source \
OEAL_SORRENTINO_RESULT=/absolute/result.json \
PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_sorrentino_friction_evidence.py
```
