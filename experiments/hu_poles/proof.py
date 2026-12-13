"""Compare every named public theorem with the pinned Lean dependency report."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FORMAL = HERE.parents[1] / "formal/hu-fscd"
CONFIG = json.loads((HERE / "contract.json").read_text())
PATTERN = r"'(HuFSCD\.\w+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def declarations():
    paths = sorted((FORMAL / "HuFSCD").glob("*.lean"))
    required = set()
    for p in paths:
        data = p.read_text()
        require(
            not re.search(r"\b(sorry|admit|axiom|unsafe|native_decide|sorryAx)\b", data),
            "unapproved token: " + p.name,
        )
        required.update("HuFSCD." + name for name in re.findall(r"^theorem (\w+)", data, re.M))
    audit = (FORMAL / "Audit.lean").read_text()
    commands = re.findall(r"^#print axioms (\S+)$", audit, re.M)
    require(
        len(required) == len(commands) == 30 and required == set(commands),
        "missing proof or audit command",
    )
    return required


def checked(text):
    allowed = set(CONFIG["lean"]["allowed_axioms"])
    output = {}
    for line in text.strip().splitlines():
        result = re.fullmatch(PATTERN, line)
        require(result is not None, "malformed audit report")
        name, raw = result.groups()
        deps = {ax.strip() for ax in (raw or "").split(",") if ax.strip()}
        require(deps <= allowed, "unapproved axiom: " + name)
        require(name not in output, "duplicate theorem: " + name)
        output[name] = sorted(deps)
    require(set(output) == declarations(), "incomplete Lean report")
    return output


def attest(fresh):
    fixed = (HERE / "proof.sha256").read_text().splitlines()
    require(len(fixed) == 11, "proof inventory")
    for line in fixed:
        value, name = line.split("  ")
        path = (HERE / name).resolve()
        require(
            path.is_relative_to(FORMAL) or path == HERE / "evidence/axioms.txt", "unexpected asset"
        )
        require(hashlib.sha256(path.read_bytes()).hexdigest() == value, "changed " + name)
    tool = (FORMAL / "lean-toolchain").read_text().strip()
    require(tool == "leanprover/lean4:v" + CONFIG["sources"]["lean"], "toolchain")
    packages = json.loads((FORMAL / "lake-manifest.json").read_text())["packages"]
    pin = next(p["rev"] for p in packages if p["name"] == "mathlib")
    require(pin == CONFIG["sources"]["mathlib"], "mathlib pin")
    expected = checked((HERE / "evidence/axioms.txt").read_text())
    if fresh:
        version = subprocess.check_output(["lean", "--version"], cwd=FORMAL, text=True)
        require("version " + CONFIG["sources"]["lean"] + "," in version, "running Lean")
        subprocess.run(["lake", "build"], cwd=FORMAL, check=True)
        out = subprocess.check_output([sys.executable, "audit_axioms.py"], cwd=FORMAL, text=True)
        require(checked(out) == expected, "transitive axiom drift")
        print(out, end="")
    return expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="actually build with Lean and query its transitive axioms",
    )
    args = parser.parse_args()
    rows = attest(args.fresh)
    print(
        f"{len(rows)} {'rechecked by Lean' if args.fresh else 'archived reports checked, Lean not rerun'}"
    )
