"""Require independent verification, matching decisions and all prior unmodified gates."""

import argparse
import json
from pathlib import Path

from basis import HERE, require, verify_source
from evidence import audit, full_compare

MANIFEST = "c6bc231dc88788cdbe0d35ff22e245d7e0d23b8960aa0456ff2080c44dc84c18"
REPORT = "3e04c8747e9c0deb24d6946abd4d32d2e50d62ffb5d18208b097fea0efeb88d1"


def compare(path):
    expected = HERE / "evidence"
    ledger = json.loads(verify_source(expected / "manifest.json", MANIFEST))
    report = json.loads(verify_source(expected / "review.json", REPORT))
    require(report["manifest"] == MANIFEST, "wrong bound report")
    produced = audit(path)
    full_compare(produced, json.loads((path / "review.json").read_bytes()))
    full_compare(dict(produced, manifest=MANIFEST), report)
    local = json.loads((path / "manifest.json").read_bytes())
    for name in ("calibration", "sources", "reductions"):
        full_compare(local[name], ledger[name])
    same = sum(
        row["sha256"] == ledger["records"][k]["sha256"] for k, row in local["records"].items()
    )
    print("Verified", produced["ticks"], "ticks and all gates. Identical NPZ:", same)
    return same


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    compare(p.parse_args().directory)
