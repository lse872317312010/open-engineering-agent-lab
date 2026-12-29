# Katz 2018 (classic 8.3): exact-source author numerical replay

An optional local benchmark, independent of the existing synthetic/classic component. It does **not** download, distribute or execute the author sources, and it does not change the paper's open scientific acceptance state. Only derived numeric comparison files and a receipt are written.

Inputs (retrieve through the public source locations and retain locally):

- Exact thesis archive PDF: <https://sce.nau.edu/capstone/projects/ME/2021/20F09_ExoskeletonActuator/Documents/1057343368-MIT.pdf>. SHA-256 `be6bf4780645b138c1a32fda45fb207ce1546ded4b8f7e6d3d7f326ea47ad8d1`.
- Actual local author Git checkout: <https://github.com/bgkatz/actuator/tree/de121f7d1f2b97f93e59c13f808778333ce42d49>. The actual SHA-1 commit and root tree objects are verified, including root tree `6c3d319b470ea7500a9cc9cc5c844f1584b876b0`. Four exact source file digests are verified against both binary committed blobs and working files, and pinned in the benchmark and receipt. A ref string without its object, a replacement or grafted history, or an altered tree or blob is rejected. Git replacements, lazy fetch and remote protocols are disabled. No author MATLAB execution; the reviewed host interpolation, native OEAL scalar compilation and native RK4 are reused.
- OEAL checkout with the exact reviewed native `algorithm_model`, `paper_source`, and `multiphysics` source bytes (unchanged between c920fb5d and the reviewed 3cbccdb9 base). The existing original `result.json` field `native_commit` refers to the **reference witness** c920fb5d, not a claim every later replay executes that commit. Separate v2 receipt records the reference, reviewed replay base, actual checkout HEAD at execution (null when installed outside a checkout) and measured identities of those three native modules; it does not claim the entire native worktree is identical to that commit.

Reproduced with Python 3.12, NumPy 2.3.5, SciPy 1.17.0, and PyMuPDF 1.26.6 on Linux. These optional scientific dependencies are not added to the default installation or CI. Use the installed OEAL editable package or `PYTHONPATH=src:.` from the checkout. Set `OPENBLAS_NUM_THREADS=1` for deterministic comparison. A different platform/library version may generate different floating-point bytes; this version fails closed rather than silently changing the reviewed hashes. Use exact LF source files and do not convert the pinned PDF or author data.

```bash
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
python -m benchmarks.classic_katz_author_data \
  --source-pdf /path/to/1057343368-MIT.pdf \
  --author-repo /path/to/actuator \
  --output-dir /existing/parent/katz-results
```

The output path must not exist (its parent must exist). A temporary staging result is checked against six fixed prior output hashes before admission. Existing outputs are not overwritten. Verification does not replay or need the optional scientific dependencies, but does verify the pinned local inputs and native source identity:

```bash
python -m benchmarks.classic_katz_author_data \
  --source-pdf /path/to/1057343368-MIT.pdf \
  --author-repo /path/to/actuator \
  --output-dir /existing/parent/katz-results --verify-only
```

The six original derived files are `NOTE.md`, `spec.json`, `result.json`, `source_label_comparison.csv`, `source_zero_contour.csv`, and `author_example_energy.csv`. `replay_receipt.json` is the seventh, new deterministic file. Verification checks exact fixed hashes, receipt scope, actual execution checkout identity and inventory, not a user-supplied checksum list. Verify the receipt with the same execution checkout HEAD; for an updated checkout, generate a fresh output directory rather than relabeling an old receipt. It is a reference replay gate under a trusted interpreter/environment, not a general adversarial-host attestation.

The original source vector comparison has 85 unique red zero-contour vertices, only 81 rectangle allowances contain zero, and four misses remain (maximum 0.946 W). Numerical agreement is conditional. Label centers are approximate, not original contour points. Raw characterization contains 67,320 rows and one clock reset; 61,174 rows are within the lookup domain. Unknown flags and original filtering/calibration remain unresolved, and those raw rows are not independent holdout data. The author-script example's 999 native integration intervals preserve the separately fitted map energy residual, not force balance. This does not reproduce original hardware, acquisition pipeline, physical motor dynamics, or control bandwidth.

## Subsequent nonzero source geometry review

New archive fingerprint `bad758e48fa3f9693569b601d0d8fed3c1e224b0f3808f5739619a23ebc09ad9`:
Of 56 geometry-bound components, 52 have at least one excluded segment;
the other four have no observed exclusion, which is not proof of passage.
49 unresolved paths belong to 48 components, with 21 unpaired labels;
the four earlier red zero-contour failures remain. Three quantity/unit
distinctions are retained; the nonzero evidence does not prove map
topology or actual hardware. The earlier author numerical replay
fingerprint `3879f1beb8349c4bce2b064dbe67e65317afb8de873f8c5cfecba92cc94b9353`
and its six sealed historical files remain the exact scope of the
existing CLI above. The new fingerprint is not an output identity of
that CLI. No original plots or raw author data are distributed.

### Portable nonzero-contour replay

The separate, reviewed nonzero geometry evidence now has its own optional local
entry point. It requires the exact original PDF, the pinned author checkout,
and both exact private historical evidence archives identified above. Only the
fixed, internally authored, byte-verified replay scripts are executed, not the
author's software. The five historical JSON outputs are checked against fixed
hashes before publication, and a separate receipt records current checkout
identity, scope and the trust boundary. No original PDF, author data or private
archive is bundled. Use the same execution checkout HEAD for receipt
verification. A clean, trusted interpreter, native checkout/cache, dependencies
and output parent are required; no adversarial-host attestation is claimed.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_katz_nonzero_contour \
  --source-pdf "$OEAL_KATZ_PDF" --author-repo "$OEAL_KATZ_AUTHOR_REPO" \
  --old-evidence-zip "$OEAL_KATZ_OLD_EVIDENCE" \
  --contour-evidence-zip "$OEAL_KATZ_CONTOUR_EVIDENCE" \
  --output-dir outputs/katz-nonzero-contour
```

Append `--verify-only` to check the pinned inputs, five historical output
hashes and exact receipt in place, without replay. The earlier zero-contour
and raw-data replay keeps its separate evidence and failure records.
