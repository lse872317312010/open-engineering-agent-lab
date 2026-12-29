"""Check algebra and its two negative controls with Lean Std."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

PATH = Path(__file__).with_name("Speed.lean")
MUTATIONS = {
    "halfImpulse": ("h^2*(l1-l0)", "h^2*(l0-l1)", 2),
    "residual": ("b-a-2*c", "b-a+2*c", 1),
}


def receipt():
    version = subprocess.check_output(["lean", "--version"], text=True).strip()
    if not version.startswith("Lean (version 4.29.0,"):
        raise ValueError("expected Lean 4.29.0")
    source = PATH.read_text(encoding="utf-8")

    def run(text):
        out = subprocess.run(["lean", "-j1", "--stdin"], cwd=PATH.parent,
                             input=text, capture_output=True, text=True, timeout=90)
        if out.stderr:
            raise ValueError(out.stderr)
        return dict(exit_code=out.returncode, stdout=out.stdout)

    base = run(source)
    axioms = dict(re.findall(r"^'LiuSpeed\.(\w+)' depends on axioms: \[([^\]]+)\]$",
                             base["stdout"], re.M))
    if base["exit_code"] or set(axioms) != set(MUTATIONS) or any(
        set(items.split(", ")) - {"propext", "Classical.choice", "Quot.sound"}
        for items in axioms.values()
    ):
        raise ValueError("unexpected Lean axiom report")
    rejected = {}
    for name, (old, new, count) in MUTATIONS.items():
        if source.count(old) != count:
            raise ValueError("mutation drift")
        trial = run(source.replace(old, new))
        diagnostic = rf"^'LiuSpeed\.{name}' depends on axioms: .*sorryAx"
        if trial["exit_code"] != 1 or trial["stdout"].count("error: \x60grind\x60 failed") != 1 \
                or not re.search(diagnostic, trial["stdout"], re.M):
            raise ValueError("wrong rejection " + name)
        rejected[name] = dict(old=old, new=new, **trial)
    return dict(version=version, source_sha256=hashlib.sha256(PATH.read_bytes()).hexdigest(),
                scope="Conditional algebra only. No theorem for OEAL, convergence or data.",
                checked=base, negative=rejected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    result = receipt()
    if args.verify:
        if result != json.loads(args.verify.read_bytes()):
            raise ValueError("receipt mismatch")
        print("Lean verified two identities and rejected two sign changes")
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
