"""Thin CLI router; do not mutate the historical scientific CLI source lock."""

import argparse
import sys
from pathlib import Path

from oeal.cli import main as existing_main


def main(argv=None):
    """Preserve all existing CLI commands and route the read-only paper index."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] != "paper-experiments":
        return existing_main(args)

    from oeal.ir import canonical
    from oeal.paper_experiments import catalog
    from oeal.paper_source import read_json

    parser = argparse.ArgumentParser(
        prog="oeal paper-experiments", description="List reviewed paper experiment entrypoints"
    )
    parser.add_argument("--queue", type=Path, help="verified local paper-discover queue")
    parser.add_argument("--doi", help="filter by exact DOI")
    options = parser.parse_args(args[1:])
    try:
        result = catalog(queue=read_json(options.queue) if options.queue else None, doi=options.doi)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(canonical(result))
    return 0
