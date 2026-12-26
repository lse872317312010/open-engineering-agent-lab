"""Test the numerical record against the frozen archive, including all failed screens."""

import argparse
import json
from pathlib import Path

from scope import HERE, check, pinned, read
from work_study import audit

# isort: split
from common import same_report

ARCHIVE = HERE / "evidence"
REFERENCE = {
    "manifest.json": "92659d88008c5a45e52fea2cb962ddd8a7a634a07f27783dda91a1a5c33f243e",
    "report.json": "1cca4520e3a7bb4362f70f42db623e8242e7a72a7b246d92305cb39f055fb61c",
}


def reference():
    for k, h in REFERENCE.items():
        pinned(ARCHIVE / k, h)
    return read(ARCHIVE / "report.json")


def portable(source):
    data = json.loads(json.dumps(source, allow_nan=False))
    del data["manifest"]
    for row in data["records"]:
        del row["origin"], row["sha256"]
        row.pop("parent_bytes_equal", None)
    return data


def verify(folder=None, jobs=1):
    expected = reference()
    result = audit(ARCHIVE if folder is None else folder, jobs)
    if folder is None:
        same_report(result, expected)
    else:
        same_report(portable(result), portable(expected))
    count = sum(
        a["sha256"] == b["sha256"]
        for a, b in zip(result["records"], expected["records"], strict=True)
    )
    check(len(result["records"]) == 144 and len(result["pairs"]) == 94, "report cardinality")
    print(
        "Reconstructed",
        len(result["records"]),
        "paths and",
        len(result["pairs"]),
        "pairs,",
        count,
        "identical NPZ digests",
    )
    print(result["outcomes"])
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--replay", type=Path, help="Path to a fresh run with all 144 files")
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    args = cli.parse_args()
    verify(args.replay, args.jobs)
