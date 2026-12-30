"""Opt-in Fang confirmation with reviewed equation-anchor roles.

The historical Fang verifier stays unchanged for reproducible archived receipts.
This profile checks the same bounded recurrence, not plant or paper acceptance.
"""

import argparse
import csv
import hashlib
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.paper_confirmation import confirm_generated as confirm_legacy
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json, verify_source

PROFILE = "fang-mfcc-fixed-recurrence-v2"
# Half-open codepoint ranges in the exact SHA-pinned transcription. The
# legacy compiler verifies validity and digest; these ranges bind semantic roles.
EQUATION_SPANS = {
    "ed": (220, 280),
    "eq": (220, 280),
    "pdn": (281, 436),
    "pqn": (281, 436),
    "fdn": (437, 520),
    "fqn": (437, 520),
    "ud": (521, 639),
    "uq": (521, 639),
}


def confirm_generated(document, source):
    """Versioned source-role check plus unchanged legacy mathematics and replay."""
    report, witnesses, columns, rows = confirm_legacy(document, source)
    for equation in document["specification"]["equations"]:
        anchor = equation["anchor"]
        if (
            anchor["page"] != 1
            or (anchor["start"], anchor["end"]) != EQUATION_SPANS[equation["name"]]
        ):
            raise ValueError(f"wrong reviewed equation anchor: {equation['name']}")
    report["profile"] = PROFILE
    report["legacy_verifier_sha256"] = report["verifier_sha256"]
    report["verifier_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report["checks"]["source_anchor_roles"] = {
        "status": "passed",
        "equations": len(EQUATION_SPANS),
        "method": "exact reviewed span per equation in SHA-pinned transcription",
    }
    return report, witnesses, columns, rows


def confirm_file(model_path, manifest_path, paper, output, *, ledger_dir=None):
    """Produce new immutable scoped confirmation artifacts after all checks pass."""
    source = verify_source(read_json(manifest_path), paper)
    report, witnesses, columns, rows = confirm_generated(read_json(model_path), source)
    output.mkdir(parents=True, exist_ok=False)
    for path, fields, records in (
        (
            output / "independent-cases.csv",
            list(witnesses[0]),
            [list(row.values()) for row in witnesses],
        ),
        (output / "trace.csv", columns, rows),
    ):
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(fields)
            writer.writerows(records)
        report[path.stem + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    ledger = ledger_dir if ledger_dir is not None else output / "ledger"
    ledger.mkdir(parents=True, exist_ok=True)
    report["ledger_object_sha256"] = record_ledger_object(
        ledger, {"algorithm_confirmation": report}
    )
    result = output / "confirmation.json"
    _write_json(result, report)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--paper", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--ledger-dir", type=Path)
    args = parser.parse_args(argv)
    result = confirm_file(
        args.model, args.source, args.paper, args.output, ledger_dir=args.ledger_dir
    )
    print(f"scoped confirmation: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
