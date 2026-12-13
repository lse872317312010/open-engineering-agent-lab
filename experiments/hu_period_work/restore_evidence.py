"""Retrieve only the predeclared native evidence, verifying each file before making it visible."""

import argparse
from pathlib import Path

from native_store import supplement
from verify_period import EVIDENCE, archived, inventory

REVISION = "1162e916fc63983b229cab88ce90b2a120734a2c"
ROOT = (
    "https://raw.githubusercontent.com/lse872317312010/open-engineering-agent-lab/"
    + REVISION
    + "/experiments/hu_period_work/evidence/"
)


def restore(folder, source=None):
    supplement(folder, inventory(), ROOT, source)
    archived(folder)
    print("All registered evidence verified in", folder)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    select = p.add_mutually_exclusive_group(required=True)
    select.add_argument("--source", type=Path, help="another complete evidence folder")
    select.add_argument(
        "--download", action="store_true", help="explicitly fetch missing evidence from GitHub"
    )
    p.add_argument("--output", type=Path, default=EVIDENCE)
    a = p.parse_args()
    restore(a.output, a.source)
