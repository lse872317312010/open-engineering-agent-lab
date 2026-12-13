"""Run one unregistered sampling-age case or recompute an exported case, offline."""

import argparse
import json
import math
from pathlib import Path

from aperture import comparisons, measured, reference
from enclosures import APERTURE_HASH, PARAMS, PLAN, classify, enclose
from inputs import HERE, Sources, config, read_inputs, require, verified

HASH = "b66559eb590799c9d9fb3e863e22374a8c512d84d77f8a4f00f67b02c34d24a9"
QUERY = json.loads(verified((HERE / "query.json").read_bytes(), HASH, "query"))
require(QUERY["contract"] == APERTURE_HASH, "unbound query")


def sources():
    cfg = config()
    members = HERE / "members"
    return Sources(cfg, read_inputs(cfg, members if members.is_dir() else None))


def run(src, hz, scale, gain, age_ns):
    request = dict(hz=hz, scale=scale, gain=gain, age_ns=age_ns)
    for key, (lo, hi) in QUERY["limits"].items():
        v = request[key]
        require(
            type(v) in (int, float) and math.isfinite(v) and lo <= v <= hi, "out of range: " + key
        )
    require(type(age_ns) is int, "integer age required")
    loop, ref = src.loop(hz, scale, gain)
    approx = measured(src, loop, scale, age_ns)
    independent = reference(src, ref, hz, scale, age_ns)
    boxes = enclose(hz, scale, gain, age_ns)
    status = classify(boxes)
    require(status != "unresolved", "no strict verdict from the exported enclosures")
    checks = comparisons(src, approx, independent, boxes)
    for k, value in checks.items():
        require(0 <= value <= PLAN["accept"][k], "cannot audit: " + k)
    return dict(
        schema=QUERY["schema"],
        evidence_level=QUERY["evidence_level"],
        contract=HASH,
        request=request,
        boxes=boxes,
        export_scale=PARAMS["export_scale"],
        status=status,
        errors=checks,
    )


def recompute(src, submitted):
    original = run(src, **submitted["request"])
    require(set(original) == set(submitted), "unexpected fields")
    for k, v in original.items():
        if k != "errors":
            require(submitted[k] == v, "inconsistent " + k)
    require(set(submitted["errors"]) == set(original["errors"]), "wrong check list")
    for k, err in submitted["errors"].items():
        require(type(err) in (int, float) and 0 <= err <= PLAN["accept"][k], "reported error: " + k)
    return original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", type=Path, help="recompute a saved JSON (skip the coordinate flags)"
    )
    parser.add_argument("--hz", type=float)
    parser.add_argument("--scale", type=float)
    parser.add_argument("--gain", type=float)
    parser.add_argument("--age-ns", type=int)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    values = (args.hz, args.scale, args.gain, args.age_ns)
    if args.check:
        if any(v is not None for v in values):
            parser.error("use either --check or four coordinates")
        require(args.check.stat().st_size <= QUERY["browser"]["max_bytes"], "oversized case")
        record = recompute(sources(), json.loads(args.check.read_text()))
    else:
        if any(v is None for v in values):
            parser.error("provide --hz --scale --gain --age-ns")
        record = run(sources(), *values)
    text = json.dumps(record, allow_nan=False, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
