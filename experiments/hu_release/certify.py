"""A conditional analytic reduction and a separate Arb check of its physical inputs."""

import argparse
import json
import re
import subprocess
from pathlib import Path

from basis import HASH, HERE, ROOT, b, require, verify_source
from compare_release import MANIFEST
from evidence import full_compare

FROZEN = "23103c1127d686db38dac7a44181b1699538eb5d9c24e7a8a771cc7b7e4a0639"
SPEC = json.loads(verify_source(HERE / "release_math.json", FROZEN))
SOURCE = "9b5644da818e6d008b8246326c61633b8a5eaac81e91f0059f8e2fbf8c7c3631"
AXIOMS = "97f9b78d982b3c0cfc798648575cadd7a9a97b264e25e1358c3bebfda8493565"
PIN = {
    "lean-toolchain": "651c8accb402b0c071cd336e9d3dc0a55516b1bfb434ddc4801f14936785b1d2",
    "lakefile.toml": "b210fb00d788cbdbec8a0583c5f6200201f7b10e59cebbf8678b52a673bfa409",
    "lake-manifest.json": "1bbc9657a8a2ba8e6742cdc13d4754d428e734dbbaf2b4858dffbc19bba5403a",
}
LAKE = ROOT / "formal/hu-fscd"
C = SPEC["numeric"]
TOOLS = SPEC["tools"]


def proof(lake=LAKE, fresh=False):
    for name, digest in PIN.items():
        verify_source(lake / name, digest)
    source = verify_source(HERE / "OneStep.lean", SOURCE).decode()
    saved = verify_source(HERE / "axioms.txt", AXIOMS).decode()
    require(
        not re.search(r"\b(sorry|admit|axiom|unsafe|native_decide|sorryAx)\b", source),
        "unapproved statement",
    )
    declared = re.findall(r"^theorem (\w+)", source, re.M)
    commands = re.findall(r"^#print axioms HuReturn\.(\w+)$", source, re.M)
    require(declared == commands and len(set(declared)) == 13, "incomplete declarations")
    reports = re.findall(r"'HuReturn\.(\w+)' depends on axioms: \[([^\]]+)\]", saved)
    require([a for a, _ in reports] == declared, "incomplete audit")
    for _, line in reports:
        require(line.split(", ") == TOOLS["allowed_axioms"], "unexpected axiom")
    if fresh:
        version = subprocess.check_output(["lean", "--version"], cwd=lake, text=True)
        require("version " + TOOLS["lean"] + "," in version, "wrong Lean")
        proc = subprocess.run(
            ["lake", "env", "lean", "-DwarningAsError=true", str(HERE / "OneStep.lean")],
            text=True,
            capture_output=True,
            cwd=lake,
            check=True,
        )
        require(proc.stdout.strip() == saved.strip(), "fresh proof drift")
    return declared


def interval(value):
    exported = value * C["export_den"]
    lo = int(exported.lower().floor().unique_fmpz())
    hi = int(exported.upper().ceil().unique_fmpz())
    require(0 <= hi - lo <= C["max_width_units"], "wide box")
    return [lo, hi]


def numerical():
    import flint
    from flint import arb

    require(
        SPEC["prior"] == HASH
        and flint.__version__ == TOOLS["python_flint"]
        and flint.__FLINT_VERSION__ == TOOLS["flint"],
        "toolchain drift",
    )
    parent = json.loads(verify_source(HERE / "evidence/manifest.json", MANIFEST))
    verify_source(HERE / "evidence/review.json", SPEC["prior_review"])
    den = C["ratio_den"]
    with flint.ctx.workprec(TOOLS["bits"]):
        n = (arb(-3) / 320).exp()
        require(n > arb(98) / 100 and n < 1, "nominal coefficient")

        def one(k):
            a = (arb(-3) * den / (320 * k)).exp()
            x = (1 - a) / (1 - n)
            direct = a * a - x * n * n
            factored = (1 - x) * (a + n - a * n)
            require(direct.overlaps(factored) and 0 < a < 1, "factor mismatch")
            require(direct < 1 and (direct < -1 or direct > -1), "no strict verdict")
            if k == C["ratio_lo"]:
                require(x > arb(12) / 5 and direct < -1, "strong mismatch")
            if k >= den // 2:
                require(-1 < direct < 1, "half bound")
            return dict(
                k=k,
                n=interval(n),
                a=interval(a),
                x=interval(x),
                factor=interval(direct),
                inside=bool(direct > -1),
            )

        registered = []
        for scale in sorted(C["applied_scales"] + C["include"]):
            row = one(round(scale * den))
            for item in parent["reductions"]:
                if item["scale"] == scale:
                    lo, hi = row["factor"]
                    r = item["rho"]
                    require(
                        max(abs(abs(x / C["export_den"]) - r) for x in (lo, hi))
                        <= C["max_jacobian_rho"],
                        "wrong reduction",
                    )
            registered.append(row)
        require(
            set(C["applied_scales"]) == {e["scale"] for e in parent["reductions"]}, "missing scales"
        )
        lo, hi = C["ratio_lo"], C["ratio_hi"]
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if one(mid)["inside"]:
                hi = mid
            else:
                lo = mid
        boundary = [one(lo), one(hi)]
        require(not boundary[0]["inside"] and boundary[1]["inside"], "bracket")
        return dict(source=SOURCE, study=FROZEN, rows=registered, boundary=boundary)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fresh", action="store_true")
    p.add_argument("--lake", type=Path, default=LAKE)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    declarations = proof(args.lake, args.fresh)
    record = numerical()
    if args.output:
        b.dump(args.output, record)
    else:
        full_compare(record, json.loads((HERE / "coefficients.json").read_bytes()))
    print(len(declarations), "fresh Lean proofs" if args.fresh else "archived reports only")
    print("Adjacent ratios", [r["k"] for r in record["boundary"]], "over", C["ratio_den"])


if __name__ == "__main__":
    main()
