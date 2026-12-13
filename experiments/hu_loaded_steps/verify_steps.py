"""Test the numerical record against the frozen archive, including all failed screens."""

import argparse
import json
from pathlib import Path

from plan import HERE, check, pin, read
from step_review import inspect_all

# isort: split
from common import same_report

ARCHIVE = HERE / "evidence"
REFERENCE = {
    "manifest.json": "fbb242edcae09e87a7090c43a8ec45701cd07cff5c6c3dc1ff7968db0cfb1cc4",
    "report.json": "bdb7a3ce92b36b97839d2029130f108ffdc0fe1fc9fde61562043cd4a637575a",
}


def reference():
    for k, h in REFERENCE.items():
        pin(ARCHIVE / k, h)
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
    result = inspect_all(ARCHIVE if folder is None else folder, jobs)
    if folder is None:
        same_report(result, expected)
    else:
        same_report(portable(result), portable(expected))
    count = sum(
        a["sha256"] == b["sha256"]
        for a, b in zip(result["records"], expected["records"], strict=True)
    )
    check(len(result["records"]) == 174 and len(result["pairs"]) == 90, "report cardinality")
    print(
        "Reconstructed",
        len(result["records"]),
        "paths and",
        len(result["pairs"]),
        "pairs,",
        count,
        "identical NPZ digests",
    )
    print(result["decisions"])
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--replay", type=Path, help="Path to a fresh run with all 174 files")
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    args = cli.parse_args()
    verify(args.replay, args.jobs)
