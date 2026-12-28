# Incremental paper diagnostics for He, Yuan and Lan

Apply after the candidate documented in [the preceding probes](paper-he-yuan-lan.md).
Use fresh output folders. These offline programs register no execution profile, callback,
controller or admission. Each uses the existing OEAL bounded equation compiler and paper
CLI, native electrical integration, stream, view and content-addressed ledger. Source
digests pin self-authored partial transcriptions, not publisher files.

```sh
export PYTHONPATH=src:.
export OPENBLAS_NUM_THREADS=1
python -m benchmarks.he_delta /tmp/oeal-r2-he
python -m benchmarks.yuan_pin_probe /tmp/oeal-r2-yuan
python -m benchmarks.lan_adc /tmp/oeal-r2-lan
python -m unittest discover -s tests -p 'test_*.py' -k he_delta -k yuan_pin_probe -k lan_adc
python -m ruff check .
```

* [He](../examples/paper/he_delta.md) separates the journal's Eqs. (4)–(9) from
  CN120377745A. Compare the sign and timing witnesses, cached and carried corrections,
  and an independently modified physical equation. A rejected sign, or stopping outside
  the evaluated exponential domain, is a recorded experimental outcome. With paired
  gating, the midpoint measurement is available before evaluating the first row pair.
  Input arcs and the approximation domain are constrained by the host experiment.
* [Yuan](../examples/paper/yuan_pin_probe.md) keeps Eqs. (16),(19) and the figure
  interpretation explicit. Seven synthetic paths use a common 1 A initial equilibrium.
  Compare the stored memory as well as current and voltage. The growth check is a
  projection evaluated numerically for a particular competing hypothesis. No unknown
  anti-windup block is admitted.
* [Lan](../examples/paper/lan_adc.md) retains the original lan_lq_pulse arithmetic.
  Compare common, independent and inverse-fitted sampling rules under declared
  timing and quantization. Filters with signed coefficients before peak selection are
  exploratory. Table rounding does not identify a filter. Some synthetic currents exceed
  ratings. No bench or hardware settings are recommended.

Inspect each evidence.json and view.json with its own ledger and streams. Each replay
directory includes a source, model, sequence and receipt. The source kind is
transcription. Component checks only concern this experiment. Scientific acceptance
remains not_evaluated. Closed-loop and full-paper admission remain blocked.
