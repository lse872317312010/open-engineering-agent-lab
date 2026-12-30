"""Explicit source-bound Zhang confirmation; preserve legacy verifier bytes."""
import argparse
import csv
import hashlib
from pathlib import Path

from benchmarks.frontier_zhang_flywheel import load_source
from oeal.agent_tools import record_ledger_object
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.zhang_confirmation import confirm


def confirm_file(model: Path, source_root: Path, output: Path):
    """Confirm the fixed Eq.10 feedback only; write new operator-local artifacts."""
    source, _ = load_source(source_root)
    report, witnesses, columns, rows = confirm(read_json(model), source)
    report["pdf_identity_checked_by_wrapper"] = True
    report["publication_wrapper_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    output.mkdir(parents=True, exist_ok=False)
    for name, fields, records in (
        ("independent-cases", list(witnesses[0]), [list(row.values()) for row in witnesses]),
        ("trace", columns, rows),
    ):
        path = output / (name + ".csv")
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(fields)
            writer.writerows(records)
        report[name + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    ledger = output / "ledger"
    ledger.mkdir()
    report["ledger_object_sha256"] = record_ledger_object(
        ledger, {"algorithm_confirmation": report}
    )
    result = output / "confirmation.json"
    _write_json(result, report)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    print(f"scoped confirmation: {confirm_file(args.model, args.source_root, args.output)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
