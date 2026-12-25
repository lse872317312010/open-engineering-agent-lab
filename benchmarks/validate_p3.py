"""Run the fixed P3 regression or independently replay a named run without writing."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from oeal.agent_tools import run_design_iteration
from oeal.ir import canonical, document_hash

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs/p3"
# Freeze the complete starter (including plant, clocks and budget), not just the 5 A goal.
GOAL_SHA256 = "606ca202c8744859ea566fc9182eabd842154fa9b4be89e00532c7fdb24c2934"


def load_goal():
    goal = json.loads((ROOT / "examples/ir/foc-experiment.json").read_text(encoding="utf-8"))
    if document_hash(goal) != GOAL_SHA256:
        raise ValueError("P3 starter differs from the frozen goal")
    return goal


def run_directory(root, run_id):
    if not re.fullmatch("[0-9a-f]{32}", run_id):
        raise ValueError("run ID must contain 32 lowercase hexadecimal digits")
    path = root / "runs" / run_id
    if any(p.is_symlink() for p in (root, path.parent, path, path / "ledger")):
        raise ValueError("P3 evidence directories cannot be symlinks")
    return path


def checked_report(iteration, run_id):
    trace = iteration["trace"]
    if not (
        iteration["passed"] is True
        and len(trace) == 2
        and trace[0]["verification"]["passed"] is False
        and trace[1]["verification"]["passed"] is True
    ):
        raise ValueError("P3 requires both the failed probe and the successful repair")
    report = {"passed": True, "repeat_sha256": document_hash(iteration), "iteration": iteration}
    if run_id is not None:
        report["run_id"] = run_id
        report["source_commit"] = os.environ["GITHUB_SHA"]
    return report


def execute(root, run_id=None):
    goal = load_goal()
    # Keep the original no-argument output contract for existing CI and consumers.
    output = root if run_id is None else run_directory(root, run_id)
    output.mkdir(parents=True, exist_ok=run_id is None)
    ledger = output / "ledger"
    first = run_design_iteration(goal, ledger)
    second = run_design_iteration(goal, ledger)
    if document_hash(first) != document_hash(second):
        raise ValueError("P3 repeat mismatch")
    report = checked_report(first, run_id)
    # Publish only a complete report. Leave a failed run's ledger for diagnosis.
    handle = NamedTemporaryFile(dir=output, mode="w", encoding="utf-8", delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            json.dump(report, handle, indent=2, allow_nan=False)
        temp.replace(output / "report.json")
    finally:
        temp.unlink(missing_ok=True)
    return report


def verify(root, run_id):
    output = run_directory(root, run_id)
    report = output / "report.json"
    ledger = output / "ledger"
    if report.is_symlink() or not report.is_file():
        raise ValueError("missing or linked P3 report")
    if len(list(ledger.iterdir())) != 5:
        raise ValueError("expected two raw runs, two verifications and the iteration")
    # Start a new protected session. It reconstructs each expected record from the
    # frozen goal, never from the report's proposals, hashes or verdicts.
    replay = run_design_iteration(load_goal(), ledger, verify_existing=True)
    expected = checked_report(replay, run_id)
    if report.read_text(encoding="utf-8") != json.dumps(expected, indent=2, allow_nan=False):
        raise ValueError("P3 report does not match this run and independent replay")
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--run-id", help="create a fresh, caller-named UUID hex evidence directory")
    mode.add_argument("--verify-run", help="replay exactly this run ID against the current source")
    args = parser.parse_args()
    try:
        if args.run_id is not None or args.verify_run is not None:
            # Do not accept an inherited revision label for a different checkout.
            os.environ["GITHUB_SHA"] = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
            ).strip()
        if args.verify_run is not None:
            report = verify(OUTPUT, args.verify_run)
            print("p3.verified: " + canonical({
                "run_id": args.verify_run, "repeat_sha256": report["repeat_sha256"],
                "source_commit": report["source_commit"],
            }))
        else:
            print("p3.json: " + json.dumps(execute(OUTPUT, args.run_id), allow_nan=False))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"P3 failed ({type(exc).__name__}): {exc}. Do not reuse old reports.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
