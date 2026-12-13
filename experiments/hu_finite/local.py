"""Run a user-selected triple or independently audit the resulting local directory."""

import argparse
import json
import math
from pathlib import Path

from audit import audit, check_saved, read_record
from binding import DIGEST, PLAN, Task, dump, require, sha

FORMAT = "oeal.t3.hu-finite.local.v1"
MAX_BYTES = 2 * 1024 * 1024


def cases(hz, scale, target_a, age_ns, pulse_ticks):
    limits = PLAN["custom"]
    for key, v in (
        ("hz", hz),
        ("scale", scale),
        ("target_abs_a", target_a),
        ("age_ns", age_ns),
        ("pulse_ticks", pulse_ticks),
    ):
        require(type(v) in (int, float) and math.isfinite(v), "non-numeric: " + key)
        lo, hi = limits[key]
        require(lo <= (abs(v) if key == "target_abs_a" else v) <= hi, "range: " + key)
    require(type(age_ns) is type(pulse_ticks) is int, "integer clock and pulse length required")
    return {
        p: Task(
            "local",
            hz,
            scale,
            target_a,
            pulse_ticks,
            limits["recovery_ticks"],
            "nominal",
            p,
            0 if p == "now" else age_ns,
            p == "predicted",
        )
        for p in limits["paired"]
    }


def package(path, request, report):
    items = cases(**request)
    manifest = json.loads((path / "manifest.json").read_bytes())
    data = dict(contract=DIGEST, kind="local", request=request, report=report, waves={})
    for k, t in items.items():
        z = read_record(path, k, t, manifest["records"][k])
        data["waves"][k] = {name: column.tolist() for name, column in z.items()}
    body = json.dumps(data, allow_nan=False, separators=(",", ":"), sort_keys=True)
    result = dict(schema=FORMAT, sha256=sha(body.encode()), data=body)
    require(len(json.dumps(result).encode()) + 128 < MAX_BYTES, "export too large")
    return result


def run(path, request):
    from simulate import produce

    items = cases(**request)
    produce(path, items, "local")
    saved = path / "review.json"
    dump(saved, audit(path, items))
    # Local-only files stay next to the wave directory to keep the audited set closed.
    return package(path, request, json.loads(saved.read_bytes()))


def inspect(path, bundle):
    require(bundle.stat().st_size <= MAX_BYTES, "oversized file")
    obj = json.loads(bundle.read_bytes())
    require(obj.keys() == {"schema", "sha256", "data"} and obj["schema"] == FORMAT, "wrong version")
    require(obj["sha256"] == sha(obj["data"].encode()), "incorrect checksum")
    data = json.loads(obj["data"])
    request = data["request"]
    actual = audit(path, cases(**request))
    saved = json.loads((path / "review.json").read_bytes())
    check_saved(actual, saved)
    require(obj == package(path, request, saved), "local export changed")
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="task", required=True)
    p = commands.add_parser("run")
    p.add_argument("--hz", required=True, type=float)
    p.add_argument("--scale", required=True, type=float)
    p.add_argument("--target-a", required=True, type=float)
    p.add_argument("--age-ns", required=True, type=int)
    p.add_argument("--pulse-ticks", required=True, type=int)
    p.add_argument("--output", type=Path, required=True)
    q = commands.add_parser("check")
    q.add_argument("output", type=Path)
    args = vars(parser.parse_args())
    path = args.pop("output")
    bundle = path.with_name(path.name + ".json")
    if args.pop("task") == "run":
        require(not bundle.exists(), "use a new name")
        dump(bundle, run(path, args))
    result = inspect(path, bundle)
    for k, v in result["results"].items():
        s = v["short"]
        print(
            k, "delivered", s["delivery"], "return", s["settled_ticks"], "ticks, joint", s["joint"]
        )
    print("Validated", bundle)


if __name__ == "__main__":
    main()
