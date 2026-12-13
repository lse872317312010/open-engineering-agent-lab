"""Check a fresh full replay against the frozen input archive and reports."""

import argparse
import json
from pathlib import Path

from audit import audit, check_saved
from binding import HERE, checked, require

MANIFEST = "d636e40b12edf9934e8eb0d01bc3a67db0922ed2366a5f4002c62d5e479647a8"
REVIEW = "74d25e023e6d452d07689ce32f838e7cbecf7929c699a4ff5253127634ba071f"


def compare(path):
    original = HERE / "evidence"
    manifest = json.loads(checked(original / "manifest.json", MANIFEST))
    expected = json.loads(checked(original / "review.json", REVIEW))
    candidate = audit(path)
    saved = json.loads((path / "review.json").read_bytes())
    check_saved(candidate, saved)
    records = json.loads((path / "manifest.json").read_bytes())["records"]
    same = sum(v["sha256"] == manifest["records"][k]["sha256"] for k, v in records.items())
    # A replay can have a different compression library or Python patch version.
    # Re-score every time step and retain every outcome, including all rejections.
    require(expected["manifest"] == MANIFEST, "wrong reference")
    check_saved(dict(candidate, manifest=MANIFEST), expected)
    print(f"{len(records)} decisions and reports reproduced. Identical NPZ: {same}.")
    return same


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    compare(p.parse_args().directory)
