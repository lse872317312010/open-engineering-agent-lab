"""Check the submitted report only after an independent raw-data reconstruction."""

import argparse
import json
from pathlib import Path

from design import HERE, pin, require
from review_factorial import audit, full_compare

MANIFEST = "35ff9f496401cfc5252dddfcadf89a292d8d5f43d0c64047a64130c0d50cea0f"
REVIEW = "158811631eda30411b8897df6e9c046af3aa5a5b99e6d24a11e7bd5bb096ede1"


def compare(root):
    expected = HERE / "evidence"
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
    print(
        "Verified",
        check["ticks"],
        "ticks and all matched feedback choices. Identical NPZ:",
        matching,
    )
    return matching


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    compare(p.parse_args().folder)
