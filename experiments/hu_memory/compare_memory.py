"""Check the submitted report only after an independent raw-data reconstruction."""

import argparse
import json
from pathlib import Path

from frozen import HOME, pin, require
from review_memory import audit, full_compare

MANIFEST = "0deee91061581826e8a5859c2ead32bf3f558395f460ad2559d4cf65ab77c1f7"
REVIEW = "545f610f096789db53e6a2274891f7447fbc41e004f6a3bf3172e169d88462d8"


def compare(root):
    expected = HOME / "evidence"
    records = json.loads(pin(expected / "manifest.json", MANIFEST))
    report = json.loads(pin(expected / "review.json", REVIEW))
    require(report["manifest"] == MANIFEST, "bound results")
    check = audit(root)
    full_compare(check, json.loads((root / "review.json").read_bytes()))
    full_compare(dict(check, manifest=MANIFEST), report)
    local = json.loads((root / "manifest.json").read_bytes())
    for name in ("sources", "calibration"):
        full_compare(local[name], records[name])
    matching = sum(
        entry["sha256"] == records["records"][k]["sha256"] for k, entry in local["records"].items()
    )
    print("Verified", check["ticks"], "ticks and both baselines. Identical NPZ:", matching)
    return matching


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    compare(p.parse_args().folder)
