# Reproduce Bauer train-only coefficients without replacing the frozen receipt

The reviewed validation uses frozen 56194-byte training receipt SHA-256
`03d17fa2ee183f528736b904de32447653079b6a8357cc0a828f022ed109ce86`.
Original prevalidation runner SHA-256
`f8723dd4525ba60f8791c3a5828747eb6301145ba662431f82a6aea3c5c5d540`.
These hashes identify exact contents, not an independent timestamp
attestation. The original prevalidation script and receipt are retained
together in the operator's private recovery bundle; no source CSVs in
that bundle. That runner was used in train mode only to recover the
12 training files; do not run its validation mode.

For independent coefficient reproduction with current reviewed source
and the same numerical environment, run the **train** mode of the
current `benchmarks.bauer_transmission_held365922` against the exact
original source ZIP (input SHA-256
`a6d7600aec05c5ba1c0896cf68d4c31e8695a2214305f9fc524e458a21661e4a`).
This creates a separate new receipt in a fresh path. The train path
does not read held-out data or use new validation results to fit.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.bauer_transmission_held365922 train \
  --archive /private/original-subset.zip --out /private/regenerated-train.json
```

Compare it with the exact frozen receipt, not with a modified copy.
Run this comparison from the repository root, passing the two private
paths; it does not fit a model or make held-out predictions:

```sh
python - /private/frozen-train.json /private/regenerated-train.json <<'PY'
import hashlib
import json
import sys
from pathlib import Path

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def canonical(path):
    raw = path.read_bytes()
    value = json.loads(raw)
    assert raw == (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()
    return value

frozen, regenerated = map(Path, sys.argv[1:3])
assert sha(frozen) == "03d17fa2ee183f528736b904de32447653079b6a8357cc0a828f022ed109ce86"
old, new = canonical(frozen), canonical(regenerated)
assert old.pop("runner_sha256") == "f8723dd4525ba60f8791c3a5828747eb6301145ba662431f82a6aea3c5c5d540"
assert new.pop("runner_sha256") == sha(Path("benchmarks/bauer_transmission_held365922.py"))
assert old["validation_records_read"] == new["validation_records_read"] == 0
assert old["training_count"] == new["training_count"] == 12
assert old["numpy"] == new["numpy"]
assert old == new, "reproduction differs; preserve both files and investigate"
print("Exact canonical content apart from actual runner identity matches.")
PY
```

This is a strict same-environment numerical criterion; it is not asserted
for arbitrary NumPy/BLAS versions. Absence of a difference is evidence of
reproduced fit content, not proof of historical execution. Do not rewrite
the runner SHA, edit the new receipt, or supply it in place of the
prevalidation frozen receipt: the `validate` gate intentionally accepts
only the prior exact SHA. The frozen validation negative remains primary.

The above procedure is documented for future use; the evidence-panel
addition did **not** rerun training or held-out evaluation.
