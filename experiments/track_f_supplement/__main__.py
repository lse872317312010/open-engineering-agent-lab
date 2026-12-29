"""OEAL Track F supplement. Only small synthetic probes and read-only numeric checks."""

import argparse
import json
from pathlib import Path

from .replay import check_checkout, compare, replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--doi", help="select one paper from the fixed Track F cohort")
    parser.add_argument("--verify", action="store_true", help="rebuild the selected checks locally")
    parser.add_argument("--archive", type=Path, help="compare to the original mergefix ZIP")
    args = parser.parse_args()
    index = replay(args.output, args.doi, verify=args.verify)
    receipt = {"actual_checkout": check_checkout(), "producer": index["actual_head"],
               "verified": args.verify,
               "ledgers": {k: v["ledger_object_sha256"] for k, v in index["by_doi"].items()}}
    if args.archive:
        receipt["historical_comparison"] = compare(args.output, args.archive)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
