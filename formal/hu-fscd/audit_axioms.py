"""Check Lean's transitive axiom reports, failing closed on missing reports."""

import re
import subprocess
from pathlib import Path

ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
ROOT = Path(__file__).resolve().parent


def main() -> None:
    expected = set(re.findall(r"^#print axioms (\S+)$", (ROOT / "Audit.lean").read_text(), re.M))
    result = subprocess.run(
        ["lake", "env", "lean", "Audit.lean"], cwd=ROOT, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, check=False,
    )
    print(result.stdout, end="")
    result.check_returncode()
    reports = re.findall(
        r"'([^']+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])",
        result.stdout,
    )
    if not expected or len(reports) != len(expected) or {name for name, _ in reports} != expected:
        raise SystemExit("Missing, duplicate, or unrecognized Lean axiom reports")
    for name, dependencies in reports:
        unexpected = {ax.strip() for ax in dependencies.split(",") if ax.strip()} - ALLOWED
        if unexpected:
            raise SystemExit(f"{name}: disallowed axioms: {sorted(unexpected)}")


if __name__ == "__main__":
    main()
