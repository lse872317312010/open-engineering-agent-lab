"""Run the exact quadrature identity with Lean 4.29.0 and a closed list of declarations."""

import argparse
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ("segment", "telescope", "equalEndSlopes", "shiftEndpoints", "averagedPeriodicWork")
EXPECTED = {"PeriodicWork." + name for name in NAMES}
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
REPORT = re.compile(
    r"'(PeriodicWork\.\w+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])"
)


def verify(text):
    seen = set()
    for row in text.strip().splitlines():
        m = REPORT.fullmatch(row)
        if not m or m[1] in seen:
            raise ValueError("unexpected or duplicate Lean output")
        if not {s.strip() for s in (m[2] or "").split(",") if s.strip()} <= ALLOWED:
            raise ValueError("unapproved dependency")
        seen.add(m[1])
    if seen != EXPECTED:
        raise ValueError("missing or unrelated theorem")


def check(lean):
    version = subprocess.check_output([lean, "--version"], cwd=HERE, text=True).strip()
    if "version 4.29.0," not in version:
        raise ValueError("run with the recorded Lean 4.29.0 toolchain")
    source = HERE / "PeriodicWork.lean"
    run = subprocess.run(
        [lean, "-j1", source.name],
        cwd=HERE,
        text=True,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    verify(run.stdout)
    print(version)
    print(run.stdout, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", default="lean", help="Lean 4.29.0 executable")
    check(parser.parse_args().lean)
