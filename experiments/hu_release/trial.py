"""Run four policies on one excitation, optionally taking the input from #138."""

import argparse
import json
from pathlib import Path

from basis import HASH, b, require, short_task
from evidence import audit, full_compare, load
from run_release import produce

SCHEMA = "oeal.t3.hu-release.trial.v1"
MAX_BYTES = 2 * 1024 * 1024


def inherit(path, profile):
    from local import inspect

    blob = path.with_name(path.name + ".json")
    inspect(path, blob)
    request = json.loads(json.loads(blob.read_bytes())["data"])["request"]
    if profile == "now":
        request["age_ns"] = 0
    return dict(request, profile=profile)


def bundle(folder, request, report):
    task = short_task(**request)
    meta = json.loads((folder / "manifest.json").read_bytes())
    tables = load(folder, "user", task, meta["records"]["user"])
    raw = {policy: {k: a.tolist() for k, a in table.items()} for policy, table in tables.items()}
    data = dict(
        contract=HASH,
        kind="local",
        request=request,
        report=report,
        waves=raw,
        reduction=meta["reductions"][0],
        calibration=meta["calibration"][0],
    )
    body = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    item = dict(schema=SCHEMA, sha256=b.sha(body.encode()), data=body)
    require(len(json.dumps(item)) + 128 < MAX_BYTES, "too large for browser")
    return item


def path_for(folder):
    return folder.with_name(folder.name + ".json")


def launch(folder, request):
    cases = {"user": short_task(**request)}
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
    require(submitted["schema"] == SCHEMA, "not a release study")
    body = submitted["data"]
    require(submitted["sha256"] == b.sha(body.encode()), "checksum mismatch")
    request = json.loads(body)["request"]
    cases = {"user": short_task(**request)}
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
        request = args if action == "run" else inherit(args["directory"], args["profile"])
        launch(output, request)
    report = check(output)
    for policy, s in report["results"]["user"].items():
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
        )
    print("Verified", path_for(output))


if __name__ == "__main__":
    main()
