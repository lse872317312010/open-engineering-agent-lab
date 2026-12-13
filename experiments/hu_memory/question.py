"""Compare three memory and trigger settings on a new, #138 or #139 excitation."""

import argparse
import json
from pathlib import Path

from frozen import FROZEN, b, base, require
from review_memory import audit, full_compare, load_memory
from run_memory import produce
from trial import inherit as inherit_finite

SCHEMA = "oeal.t3.hu-memory.trial.v1"
MAX_BYTES = 2 * 1024 * 1024


def inherit_release(path):
    from trial import check as prior_check

    prior_check(path)
    return json.loads(json.loads(path_for(path).read_bytes())["data"])["request"]


def bundle(folder, request, report):
    task = base.short_task(**request)
    meta = json.loads((folder / "manifest.json").read_bytes())
    tables = load_memory(folder, "user", task, meta["records"]["user"], None, None)
    raw = {policy: {k: a.tolist() for k, a in table.items()} for policy, table in tables.items()}
    data = dict(
        contract=FROZEN,
        kind="local",
        request=request,
        report=report,
        waves=raw,
        calibration=meta["calibration"][0],
    )
    body = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    item = dict(schema=SCHEMA, sha256=b.sha(body.encode()), data=body)
    require(len(json.dumps(item)) + 128 < MAX_BYTES, "too large for browser")
    return item


def path_for(folder):
    return folder.with_name(folder.name + ".json")


def launch(folder, request):
    cases = {"user": base.short_task(**request)}
    dest = path_for(folder)
    require(not dest.exists(), "choose a new output path")
    produce(folder, cases)
    report = audit(folder, cases)
    b.dump(folder / "review.json", report)
    b.dump(dest, bundle(folder, request, report))
    return report


def check(folder):
    dest = path_for(folder)
    require(dest.stat().st_size <= MAX_BYTES, "local export exceeds 2 MiB")
    submitted = json.loads(dest.read_bytes())
    require(submitted["schema"] == SCHEMA, "not a memory study")
    body = submitted["data"]
    require(submitted["sha256"] == b.sha(body.encode()), "checksum mismatch")
    request = json.loads(body)["request"]
    cases = {"user": base.short_task(**request)}
    actual = audit(folder, cases)
    stored = json.loads((folder / "review.json").read_bytes())
    full_compare(actual, stored)
    require(submitted == bundle(folder, request, stored), "export differs from verified records")
    return actual


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="action", required=True)
    run = commands.add_parser("run")
    run.add_argument("--hz", type=float, required=True)
    run.add_argument("--scale", type=float, required=True)
    run.add_argument("--target-a", type=float, required=True)
    run.add_argument("--pulse-ticks", type=int, required=True)
    run.add_argument("--age-ns", type=int, required=True)
    previous = commands.add_parser("from-release")
    previous.add_argument("directory", type=Path)
    previous.add_argument("--output", type=Path, required=True)
    old = commands.add_parser("from-finite")
    old.add_argument("directory", type=Path)
    for c in (run, old):
        c.add_argument("--profile", choices=["now", "raw", "predicted"], required=True)
        c.add_argument("--output", type=Path, required=True)
    commands.add_parser("check").add_argument("output", type=Path)
    args = vars(p.parse_args())
    output = args.pop("output")
    action = args.pop("action")
    if action != "check":
        request = (
            args
            if action == "run"
            else inherit_release(args["directory"])
            if action == "from-release"
            else inherit_finite(args["directory"], args["profile"])
        )
        launch(output, request)
    report = check(output)
    for policy, s in report["results"]["user"]["scores"].items():
        print(
            policy,
            "trigger",
            s["trigger"],
            "delivery",
            s["delivery"],
            "return ticks",
            s["settled_ticks"],
            "joint",
            s["joint"],
            "copper mJ",
            1000 * s["energy"]["total"]["copper_j"],
            "peak A",
            s["energy"]["total"]["peak_a"],
        )
    print("Verified", path_for(output))


if __name__ == "__main__":
    main()
