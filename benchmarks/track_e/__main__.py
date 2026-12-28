"""Export or verify bounded OEAL paper probes. Use a fresh destination for every run."""

import argparse
import json
from pathlib import Path

from benchmarks.track_e.evidence import PAPERS, replay, verify_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--paper", choices=PAPERS, action="append", help="default all four")
    parser.add_argument("--extended", action="store_true", help="Liu full history, 65.6M ticks")
    parser.add_argument("--lean", action="store_true", help="run Lean and audit axioms")
    parser.add_argument("--verify", action="store_true", help="check an existing export offline")
    args = parser.parse_args()
    if args.verify:
        if args.paper or args.extended or args.lean:
            parser.error("--verify only takes the output directory")
        result = verify_bundle(args.output)
    else:
        names = list(dict.fromkeys(args.paper or PAPERS))
        if args.extended and "liu" not in names:
            parser.error("--extended requires Liu")
        result = replay(args.output, names, extended=args.extended, lean=args.lean)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
