"""Read the archived pulses and run only the six new E interventions."""
import argparse
import json
from importlib.util import find_spec
from pathlib import Path

from . import study


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--archive", type=Path, help="original OEAL-E-Joint.zip")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--math", action="store_true", help="equations only, no data or drive")
    args = parser.parse_args()
    if find_spec("scipy") is None:
        parser.error("research requires SciPy, tested with 1.15.3")
    if args.math:
        if args.output or args.archive or args.verify:
            parser.error("run --math alone")
        data = dict(checks=study.math_checks(), scientific_acceptance="not_evaluated",
                    scope="conditional algebra and linear design only")
    else:
        if not args.output or not args.archive:
            parser.error("supply OUTPUT and --archive OEAL-E-Joint.zip, or use --math")
        data = study.run(args.output.absolute(), args.archive, args.jobs, args.verify)
    print(json.dumps(data, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
