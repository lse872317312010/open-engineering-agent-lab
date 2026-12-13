"""Fail closed on wrong identities, coverage, schedules, score changes or stale claims."""

import json
import sys
from pathlib import Path

from analyze import PRIMARY, analyze, reference
from isolates import require
from matrix import ROOT, groups, header, selected


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    path.write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False) + "\n")


def score(out, req):
    settings, pair = req["settings"], req["pair"]
    report = read(out / "report.json")
    entries = report.pop("records")
    require(report == header(settings, pair), "protocol or selection mismatch")
    expected = [c.key for c in selected(settings, pair)]
    require([e["row"]["key"] for e in entries] == expected, "missing, duplicate or relabelled row")
    records = dict(zip(expected, entries, strict=True))
    findings = analyze(out, groups(settings, pair), records, req["portable"], pair)
    return dict(**report, records=entries, **findings)


def expected_subset(ref, settings, pair):
    keys = [c.key for c in selected(settings, pair)]
    by = {r["row"]["key"]: r for r in ref["records"]}
    require(len(by) == len(ref["records"]) and set(keys) <= by.keys(), "reference coverage")
    if ref["settings"] == settings and ref["pair"] == pair:
        return ref
    require(
        ref["settings"] == {} and ref["pair"] is None and "angle" not in settings,
        "incompatible reference selection",
    )
    blocks = []
    for closed, _, _ in groups(settings, pair):
        c = closed[0]
        parts = [
            b
            for b in ref["blocks"]
            if (b["seed"], b["direction"], b["initial_mdeg"])
            == (c.seed, c.direction, c.initial_mdeg)
        ]
        require(len(parts) == 1, "reference block identity")
        b = parts[0]
        pairs = [s for s in b["pairs"] if pair is None or s["grids"][0] == pair]
        require(len(pairs) == (3 if pair is None else 1), "reference pair coverage")
        blocks.append(dict(b, pairs=pairs))
    return dict(
        ref,
        settings=settings,
        pair=pair,
        blocks=blocks,
        records=[by[k] for k in keys],
        summary=None,
    )


def match(actual, ref, portable):
    source = expected_subset(ref, actual["settings"], actual["pair"])
    if not portable:
        if source["summary"] is None:
            actual = dict(actual, summary=None)
        require(actual == source, "local replay drift")
        return
    for k in header(actual["settings"], actual["pair"]):
        require(actual[k] == source[k], "identity " + k)
    diffs = []
    for item, want in zip(actual["records"], source["records"], strict=True):
        a, b = item["row"], want["row"]
        changes = reference(a, b, True)
        if changes or a["sha256"] != b["sha256"] or item["aux"]["sha256"] != want["aux"]["sha256"]:
            diffs.append(dict(key=a["key"], arrays=changes))
    for a, b in zip(actual["blocks"], source["blocks"], strict=True):
        for k in ("seed", "initial_mdeg", "direction"):
            require(a[k] == b[k], "block identity")
        for x, y in zip(a["pairs"], b["pairs"], strict=True):
            for k in ("grids", "eligible", "verdict"):
                require(x[k] == y[k], "natural ranking drift")
            for u, v in [(x, y)] + [(x["arms"][k], y["arms"][k]) for k in ("pi", "hu_dual")]:
                require(
                    u["metrics"][PRIMARY]["screen"] == v["metrics"][PRIMARY]["screen"],
                    "primary sensitivity drift",
                )
            for k, arm in x["arms"].items():
                other = y["arms"][k]
                require(arm["cases"] == other["cases"], "arm identity")
                require(arm["replay_pass"] == other["replay_pass"], "replay eligibility drift")
                if not diffs:
                    require(arm["events"] == other["events"], "same-file event drift")
    print("portable channel differences", json.dumps(diffs), flush=True)


def validate(out, req):
    observed = score(out, req)
    if req["expect"]:
        match(observed, read(Path(req["expect"])), req["portable"])
    saved = out / "review.json"
    if req["verify"] or saved.exists():
        require(read(saved) == observed, "stale review")
    else:
        write(saved, observed)
    print(observed["evidence_level"], observed["summary"], flush=True)
    for b in observed["blocks"]:
        print(
            b["direction"],
            b["seed"],
            [(p["grids"], p["metrics"][PRIMARY]["screen"]) for p in b["pairs"]],
            flush=True,
        )


if __name__ == "__main__":
    validate(Path(sys.argv[1]), read(ROOT / "request.json"))
