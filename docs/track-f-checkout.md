# Track F replay after integration

Run from the OEAL root with the Track F dependencies in
[the component instructions](../experiments/track_f/README.md). Use a checkout with
history back to the reviewed commit. The verifier performs no fetch.

```sh
export PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m experiments.track_f_checkout
python -m unittest discover -s tests -p test_track_f_checkout.py -v
python -m experiments.track_f.followup.replay "$ARCHIVE" --verify 2>review.json
python -m experiments.track_f.followup.replay "$NEW_OUTPUT" 2>run.json
```

`ARCHIVE` is an existing replay directory. `NEW_OUTPUT` must be absent and outside the source
directory. Use `--require-lean` for a local proof rerun and `--reproduce` on a saved output
for a byte comparison under the same environment. The independent observer CLI check is
`python -m experiments.track_f.wrobel.check_cli "$ARCHIVE/baseline" 2>cli-review.json`.
Each CLI writes a checkout receipt to stderr. Check the process exit status separately.

* `base_commit` / `evidence_base` is the latest reviewed ancestor,
  `1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f` or
  `2afcdca77f75e93babd9d613a26ef5111f49a2e3`. The receipt records the actual verifier HEAD.
  New provenance records its own producer HEAD, source hashes and deltas. A producer must
  be the same commit or a real ancestor with the same native and fixture inventory.
* Only the original two complete manifest hashes and their component provenance hashes
  select archived source identities. The verifier checks both the reviewed live adapter
  and its original inventory. The old outputs stay unchanged. As with the original OEAL
  ledger, review the verifier and its pins before relying on it. File hashes are not
  authenticated authorship or scientific approval.
* Tracked new top-level Python modules without package collisions are listed by SHA-256.
  Changes to `cli.py` or `paper_confirmation.py` require fresh evidence. The native studies
  use Python APIs. The separate CLI check must run again to make a CLI comparison.
  Verify old receipts on the original pin if either dispatcher changed. Other changes
  to reviewed native sources, the benchmark or bound fixtures require source review.
  An uncommitted native override, extra import candidate or unrelated history fails.
* The stdlib test works with the existing depth-one CI checkout. It checks release bytes
  and uses temporary Git histories for the ancestry tests. Replay itself requires the
  ancestor object and the history linking it to HEAD.
