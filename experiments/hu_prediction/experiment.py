"""Run and verify a local factorial replay. Never promote local data into the archive."""

import argparse
import json
from pathlib import Path

from design import HASH, b, local_task, require
from question import check as prior_check
from question import path_for
from review_factorial import audit, full_compare, read
from run_factorial import owners, produce
from spectral import certified, coefficients

SCHEMA = "oeal.t3.hu-prediction.trial.v1"
SIZE = 2 * 1024 * 1024


def previous(path):
    prior_check(path)
    req = json.loads(json.loads(path_for(path).read_bytes())["data"])["request"]
    name = req.pop("profile")
    require(name in ("raw", "predicted", "now"), "unknown parent profile")
    if name == "now":
        require(req["age_ns"] == 0, "instantaneous age")
    return req


def bundle(folder, request, report):
    task = local_task(**request)
    meta = json.loads((folder / "manifest.json").read_bytes())
    tables = read(folder, "user", task, meta["records"]["user"])
    waves = {
        p: {name: col.tolist() for name, col in tables[p].items()}
        for p in dict.fromkeys(owners(task).values())
    }
    payload = dict(
        contract=HASH,
        kind="local",
        request=request,
        report=report,
        owners=owners(task),
        calibration=meta["calibration"][0],
        waves=waves,
        coefficients=coefficients(task.scale, task.age_ns),
        interval=certified(task.scale, task.age_ns),
    )
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    item = dict(schema=SCHEMA, sha256=b.sha(body.encode()), data=body)
    require(len(json.dumps(item).encode()) + 128 < SIZE, "file too large")
    return item


def launch(folder, request):
    dest = path_for(folder)
    require(not dest.exists(), "output file exists")
    task = local_task(**request)
    certified(task.scale, task.age_ns)
    produce(folder, task)
    report = audit(folder, task)
    item = bundle(folder, request, report)
    b.dump(folder / "review.json", report)
    b.dump(dest, item)
    return report


def check(folder):
    dest = path_for(folder)
    require(dest.stat().st_size <= SIZE, "oversize file")
    msg = json.loads(dest.read_bytes())
    require(
        msg["schema"] == SCHEMA and msg["sha256"] == b.sha(msg["data"].encode()), "corrupt bundle"
    )
    request = json.loads(msg["data"])["request"]
    task = local_task(**request)
    result = audit(folder, task)
    saved = json.loads((folder / "review.json").read_bytes())
    full_compare(result, saved)
    require(msg == bundle(folder, request, saved), "replay differs from local record")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("run")
    for key in ("hz", "scale", "target-a", "age-ns", "pulse-ticks"):
        run.add_argument(
            "--" + key, type=int if key in ("age-ns", "pulse-ticks") else float, required=True
        )
    inherited = commands.add_parser("from-memory")
    inherited.add_argument("directory", type=Path)
    for c in (run, inherited):
        c.add_argument("--output", required=True, type=Path)
    commands.add_parser("check").add_argument("output", type=Path)
    args = vars(parser.parse_args())
    action = args.pop("action")
    dest = args.pop("output")
    if action != "check":
        launch(dest, args if action == "run" else previous(args["directory"]))
    doc = check(dest)
    for name, s in doc["results"]["user"]["scores"].items():
        print(
            name,
            "delivery",
            s["delivery"],
            "settled ticks",
            s["settled_ticks"],
            "joint",
            s["joint"],
            "copper mJ",
            s["energy"]["total"]["copper_j"] * 1000,
            "peak A",
            s["energy"]["total"]["peak_a"],
        )
    print("Verified", path_for(dest))


if __name__ == "__main__":
    main()
