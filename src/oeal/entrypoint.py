"""Thin CLI router; do not mutate the historical scientific CLI source lock."""

import argparse
import sys
from pathlib import Path

from oeal.cli import main as existing_main


def main(argv=None):
    """Preserve the historical CLI and route opt-in paper review tools."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "paper-pdf-audit":
        return _pdf_audit(args[1:])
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


def _pdf_audit(argv):
    from oeal.paper_pdf_audit import audit_file

    parser = argparse.ArgumentParser(
        prog="oeal paper-pdf-audit",
        description="Review-only, reversible extraction audit for invalid PDF control glyphs",
    )
    parser.add_argument("paper", type=Path)
    parser.add_argument("--citation", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    options = parser.parse_args(argv)
    try:
        result = audit_file(
            options.paper,
            options.output,
            citation=options.citation,
            verify_only=options.verify_only,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(
        f"review-only audit: {options.output} ({result['control_count']} control glyphs; "
        "not a paper-source manifest)"
    )
    return 0
