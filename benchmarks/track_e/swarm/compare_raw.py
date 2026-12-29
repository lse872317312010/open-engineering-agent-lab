"""Compare every native CSV and inner trace byte-for-byte, independent of ledger layout."""
import argparse
import hashlib
import json
from pathlib import Path

from catalog import MAIN, PAPERS
from projection import require, sha

COVERAGE = dict(zhang=(12, 0), liu=(9, 0), wang=(18, 0), kahsay=(15, 15))


def inventory(folder, paper):
    require(folder.is_dir() and not folder.is_symlink(), "invalid raw collection")
    hashes = {}
    for file in sorted(folder.rglob("*")):
        require(not file.is_symlink(), "linked trace")
        if file.suffix in (".csv", ".npz"):
            require(file.name not in hashes, "trace name is not unique")
            hashes[file.name] = sha(file)
    counts = tuple(sum(name.endswith(ext) for name in hashes) for ext in (".csv", ".npz"))
    require(counts == COVERAGE[paper], "incomplete "+paper+" trace inventory")
    return hashes


def report(paper, first, second):
    a, b = inventory(first, paper), inventory(second, paper)
    require(a == b, paper+" trace hash mismatch")
    raw = "".join(f"{a[k]}  {k}\n" for k in sorted(a))
    return dict(doi=PAPERS[paper]["doi"], base=MAIN, scope="matched file bytes only",
                csv=COVERAGE[paper][0], npz=COVERAGE[paper][1],
                inventory_sha256=hashlib.sha256(raw.encode()).hexdigest(), file_sha256=a)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--paper", choices=tuple(PAPERS), required=True)
    ap.add_argument("first", type=Path, help="first per-paper output")
    ap.add_argument("second", type=Path, help="independently generated per-paper output")
    opts = ap.parse_args()
    print(json.dumps(report(opts.paper, opts.first, opts.second), sort_keys=True, indent=2))
