# Track F · Four component replays

This isolated experiment and its [extension](followup/README.md) run at the reviewed
[1bf3f1e](https://github.com/lse872317312010/open-engineering-agent-lab/commit/1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f)
or the original OEAL pin
[2afcdca77f75e93babd9d613a26ef5111f49a2e3](https://github.com/lse872317312010/open-engineering-agent-lab/commit/2afcdca77f75e93babd9d613a26ef5111f49a2e3).
It changes no native module, accepted controller, benchmark, registered study, workflow or gate.
All four records carry `scientific_acceptance = not_evaluated`,
`closed_loop_admission = blocked` and `evidence_level = model_simulated`.
An exit code of zero concerns the stated component and integrity checks only.
No benchmark score, hardware run or reproduction of closed-loop performance is claimed.

## Reproduce

Use a clean **detached** checkout of the linked SHA. From its root, after applying
the patch, run the following in a Python 3.12 environment. The delivered replay used
CPython 3.12.14 on Linux x86-64. The additional SciPy dependency supplies the scalar
root finder, activation primitive and numerical routines. OEAL supplies the plants.

```sh
python -m pip install -e '.[dev]' numpy==2.3.5 scipy==1.17.0 jsonschema==4.26.0 pytest==8.4.2 ruff==0.17.8
export PYTHONPATH=src PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
ruff check .
python -m pytest -q tests experiments/track_f
python -m experiments.track_f.replay ../track-f-run --require-lean
python -m experiments.track_f.replay ../track-f-run --verify --require-lean
python -m experiments.track_f.wrobel.check_cli ../track-f-run
python -m experiments.track_f.report ../track-f-run
```

Use a fresh output directory for each run. The renderer writes `index.html` exactly once.
Open that local report offline. For one paper add the same `--paper wrobel`, `--paper yan`,
`--paper thermal` or `--paper sheng` to the replay, verification and report commands.
The separate CLI check applies only to a directory containing Wróbel. Normal replay
does not access the network, invoke MATLAB or Simulink, train a network or require raw data.

Put the [Lean 4.29.0 release](https://github.com/leanprover/lean4/releases/tag/v4.29.0)
on PATH for the recorded proof checks. The Linux archive `lean-4.29.0-linux.tar.zst`
used here had SHA-256 `089f7e513ed3e9436d191f4986330c0b53809c86b5997f5eb7f25550c374fa48`.
If Lean is absent, omit `--require-lean` and fresh results explicitly say `not_run`.
If a different Lean version is on PATH the check refuses it. On a saved result
`--verify` checks the recorded log, names, allowed axioms and proof hash. Adding
`--require-lean` re-executes Lean and compares output. The tested release uses Std
alone, warnings as errors, and only propext, Classical.choice and Quot.sound.
There are 14 distinct rational statements including one shared thermal inequality.
No theorem verifies the Python runtime, physical validity, weight values or source
interpretation. Calculus, polynomial sign arguments and finite integer checks outside
those statements have their own scope. Different numerical libraries can change
last bits. Compare raw hashes only in a matched environment.

## Evidence and limits

| Source and local derivation | Runnable scope | Key comparison |
|---|---|---|
| [Wróbel](https://www.mdpi.com/1996-1073/18/23/6113) · [notes](wrobel/source.md) | 2,000 old-state error samples, 500 µs. OEAL generated observers, separate native undamped shaft and 27 bounded move pairs. | Peak matrix-reference discrepancy 8.88 × 10⁻¹⁵ p.u. None of four classic MAEs fall in Table 2 rounding intervals. With the conditional 2 p.u. jump, nonnegative normalized fusion gives load MAE ≥ 0.053025009921217 p.u. Table 2 rounds to at most 0.0485. |
| [Yan](https://www.mdpi.com/2079-9292/13/4/699) · [notes](yan/source.md) | 102 static current commands, two machines and three laws. Common OEAL PMSM torque map. Rated outputs on scheme 3 are 19.020317 and 3.880917 N·m. | Each of 96 nonzero circles has one maximizing point on its scheme objective. The largest exact torque interval is 1.42 × 10⁻¹⁰ N·m wide. Nominal Ld is closer on all 162 readable red rows of Fig. 14. Figs. 10c and 16c disagree with the rated endpoints. |
| [Kirchgässner](https://arxiv.org/html/2103.16323v2) · [notes](thermal/source.md) | Eq. (8) and optional compatible checkpoint interface. Synthetic 200 × 0.5 s OEAL thermal case with a separate optional local aggregate check. | Rate residual ≤ 4.27 × 10⁻¹⁴ K/s. After ambient initialization, 2 of 4 states differ by more than 10 K at 100 s in this fixture. A direct parameter count gives 1,511 versus 1,525 reported. No checkpoint used. |
| [Sheng](https://www.mdpi.com/2673-2688/6/8/173) · [notes](sheng/source.md) | Eq. (4), recurrent and local checks, SC-SE and Fig. 9/10 function interfaces. Six synthetic intervals. The optional source check emits aggregates only. | First junction update 62.5 °C versus native 83.096512 °C. The gap falls to 0.066136 K with 128 subdivisions. Fig. 12 and Table 3 disagree. Inputs 10 versus 13 and hidden widths 112 versus 128 are unresolved. |

- **Wróbel.** The time constants are conditional stand values, the load schedule is read
  from a chart and the observer dynamics use matched Euler and ideal sensing. No Eq. (20)
  settings, zero guard, Q/R, explicit regions, or actual MPC commands were recovered.
  The reciprocal fusion and three-step forecast are labeled synthetic probes. Integer
  bounds assume no resets and nonnegative normalized weights. Even for arbitrary common
  load changes from tick 1000, the maximum MAE improvement under these assumptions
  is 0.05178144595682875 p.u. The rounded table needs at least 0.062. Verify assumptions
  independently before interpreting this discrepancy.
- **Yan.** The fixed-law intercepts are a reconstruction choice. 18 of 102 points
  are outside the approximate common marker support. The 32.9 mH identified value
  remains primary. No inferred Ld from the figure feeds the model. Raw paired
  voltage, offset and torque records are unavailable. No dynamic PMSM or PWM claim.
- **Thermal.** Both groups exercise their own equations on native OEAL thermal
  ports. The first two synthetic power intervals coincide. Subsequent cases differ.
  The sampled case and sink temperatures are supplied as boundaries. The OEAL nodes
  do not represent measurements of the Paderborn motor. Two short excerpts from
  the same author notebook overlap and must never be treated as independent test sets.
  A post-hoc coldest-node check conditions on resetting from each measured row. It
  allows for display rounding only. Its small negative increments are not a validation
  error estimate and may reflect noise. Neither paper has a verified trained replay.

## Where to inspect

1. `profiles.json` locks DOI, public URL, local UTF-8 transcription and input file
   digests, native anchor spans and ordered column/unit signatures. Each `source.md`
   distinguishes the source equations, inference, checks and additional diagnostics.
   An anchor authenticates the local notes only. Publisher PDFs are not redistributed.
2. `index.json` maps all requested DOIs to a disposition, primary row count, SHA-256
   and evidence id. Each paper directory contains its own `result.json`, OEAL
   `source.json`, `trace.csv`, supplementary evidence and `view.json`.
   `provenance.json` contains the code digests, environment and full Lean output.
   The ledger filenames are canonical OEAL document hashes. Byte checksums of files
   including their final newline are different by design.
3. `replay.py` uses `oeal.studies.stream` for supported SI columns and retains all
   other units and static coordinates in a separate numeric stream. The ledger uses
   `oeal.agent_tools.record_ledger_object`. `view.py` projects existing node, parameter
   and signal constructors. The custom schemas are experimental extensions outside
   the official study registry. The offline HTML embeds the P6 chart with adjusted
   tick labels and margins. It reads the recorded comparisons and exports the saved
   files. It does not generate model scores. Rebuilding requires a clean native base.
4. `audit.py` checks sample order and units, looks at negative cases and independently
   recomputes bank differences, current-circle stationarity and thermal balances from CSV.
   `--verify` binds existing data to the current code and rechecks these quantities.
   Rerun in a fresh directory to recompute all model outputs. The companion CLI
   script regenerates both observer artifacts, compares native receipts and CSV bytes,
   then checks the two generated classic error sequences against stored old states.
5. See `convex_bounds.csv` and `angular_bounds.csv` together with their source notes
   for exact integer scales. `refinement.csv` checks native time refinement. The
   local measurement checker discards temporary CSV files before returning aggregates. The exact numbers,
   input arrays, per-signal semantics and failed comparisons stay in the records.

## Provenance and terms

OEAL remains subject to [its full license](../../LICENSE), LicenseRef-MITNC-1.1.
The historical [author TNNCell](https://github.com/wkirgsn/thermal-nn/blob/62699bc99ce6a6a8170136e32f11a4a34f4503a4/aux/lptn_model.py)
is covered by the retained [MIT notice](thermal/AUTHOR-LICENSE.txt).
For the optional local check, attribute the displayed measurements to Kirchgässner,
Wallscheid and Böcker, [Electric Motor Temperature](https://www.kaggle.com/dsv/2161054),
DOI 10.34740/KAGGLE/DSV/2161054. Retain [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
as indicated by the catalogue cited in the thermal notes. The exact input evidence
was the first author's pinned notebook output. Dataset file bytes and full license
metadata for that exact Kaggle revision were unavailable. No Kaggle file, original
notebook, sensor observations, publisher images or trained arrays are bundled. For the optional source
check, see [the instructions](thermal/source.md) and include `--sheng`.
