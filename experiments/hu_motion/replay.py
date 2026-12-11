"""Audit published waveforms, replay the experiments or repeat the native field solve."""

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "experiments/hu_motion"))
from audit import audit  # noqa: E402
from common import check, read, sha, write  # noqa: E402
from compare import compare  # noqa: E402
from drive import run  # noqa: E402
from native import witness  # noqa: E402


def same_report(observed, expected, path="report"):
    if isinstance(expected, dict):
        check(observed.keys() == expected.keys(), path)
        for key, value in expected.items():
            same_report(observed[key], value, path + "." + key)
    elif isinstance(expected, list):
        for n, (a, b) in enumerate(zip(observed, expected, strict=True)):
            same_report(a, b, f"{path}[{n}]")
    elif type(expected) is float:
        check(math.isclose(observed, expected, abs_tol=1e-11, rel_tol=1e-8), path)
    else:
        check(observed == expected, path)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=["check-published", "run", "field"])
    cli.add_argument("--output", type=Path)
    cli.add_argument("--solver", type=Path)
    cli.add_argument("--jobs", type=int, default=1)
    a = cli.parse_args()
    if a.command != "check-published" and (a.output is None or a.output.exists()):
        cli.error("choose a new --output")
    published = ROOT / "expected"
    if a.command == "check-published":
        for row in (ROOT / "SHA256SUMS").read_text().splitlines():
            digest, name = row.split("  ", 1)
            check(sha(ROOT / name) == digest, "package checksum: " + name)
        same_report(audit(published, ROOT), read(published / "report.json"))
        same_report(witness(published, ROOT, ROOT / "native"), read(published / "native.json"))
    elif a.command == "field":
        if not a.solver:
            cli.error("--solver must point to femmcli")
        witness(published, ROOT, a.output, a.solver)
    else:
        if a.jobs < 1:
            cli.error("--jobs must be at least one")
        run(ROOT, a.output, a.jobs)
        report = audit(a.output, ROOT)
        write(a.output / "report.json", report)
        original = read(published / "report.json")
        compare(original, report)
    print("Completed", a.command)


if __name__ == "__main__":
    main()
