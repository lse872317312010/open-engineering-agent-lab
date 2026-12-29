"""Run or recheck only the paired Track F engineering probes."""

import argparse
import json
from pathlib import Path

from .replay import check_checkout, replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--doi", help="one DOI from the fixed Track F cohort")
    parser.add_argument("--verify", action="store_true", help="compare a clean reconstruction")
    args = parser.parse_args()
    index = replay(args.output, args.doi, verify=args.verify)
    print(json.dumps({
        "actual_checkout": check_checkout()["actual_head"],
        "producer": index["actual_head"], "verified": args.verify,
        "ledgers": {d: row["ledger_object_sha256"] for d, row in index["by_doi"].items()},
    }, indent=2))


if __name__ == "__main__":
    main()
