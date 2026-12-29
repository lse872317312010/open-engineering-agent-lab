"""Source-specific port experiments for Track E. Run from OEAL with PYTHONPATH=src:."""

import argparse
import json
from importlib.util import find_spec
from pathlib import Path

from benchmarks.track_e import evidence
from oeal.paper_source import read_json

from .study import study


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--verify", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--paper", choices=evidence.PAPERS)
    group.add_argument("--doi", choices=[p.DOI for p in evidence.PAPERS.values()])
    args = parser.parse_args()
    if find_spec("scipy") is None:
        parser.error("research audit requires SciPy (tested with 1.15.3)")
    papers = [
        k
        for k, p in evidence.PAPERS.items()
        if args.paper in (k, None) and args.doi in (p.DOI, None)
    ]
    if args.verify and not args.paper and not args.doi:
        index = args.output / "inputs.json"
        if index.absolute() != index.resolve():
            parser.error("linked study path")
        saved = read_json(index)["selection"]
        if saved not in [papers, *[[p] for p in papers]]:
            parser.error("invalid original paper selection")
        papers = saved
    print(json.dumps(study(args.output.absolute(), papers, args.jobs, args.verify), indent=2))


if __name__ == "__main__":
    main()
