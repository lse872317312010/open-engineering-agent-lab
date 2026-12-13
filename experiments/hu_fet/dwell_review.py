"""Check whether holding time accounts for incomplete drain recovery in the resistive cell."""

import argparse
import json
from pathlib import Path

from acquisition import ROOT, check, sha, write_json
from archive import batch, read
from dwell import LENGTHS, PIN, jobs, key, selected
from fet_study import export_csv, summary
from fixture import STEPS
from measure import ALL_TIMES, GATES, analyze, compare

REVIEW = "6982dafcb42ccd42f9a07bdd933b62d1923fbd5f9aab4988fd5bfc5282c85cf4"
MANIFEST = "deaa1deb0c1906d6bb84780b163ba5f5e3ba76f8906bae96862188017416de55"


def resolution(result):
    reasons = list(result["reasons"])
    for name in ("coarse", "fine"):
        r = result[name]["second"]
        for flag, test in (
            ("drift", r["window_pp_v"] > GATES["settled_cycle_v"]),
            ("rail", abs(r["off_gap_v"]) > 1e-3),
            ("missing", bool(r["missing"])),
            ("negative", r["excess_nj"] < 0),
        ):
            if test:
                reasons.append(name + "_" + flag)
    return dict(passed=not reasons, reasons=reasons)


def compare_length(left, right):
    a, b = left["fine"]["second"], right["fine"]["second"]
    drift = {}
    failed = []
    for k in ALL_TIMES:
        drift[k] = None if (a[k] is None or b[k] is None) else b[k] - a[k]
        if drift[k] is None or abs(drift[k]) > GATES["grid_time_abs_ns"]:
            failed.append(k)
    excess = b["excess_nj"] - a["excess_nj"]
    limit = GATES["grid_excess_abs_nj"] + GATES["grid_excess_relative"] * abs(b["excess_nj"])
    if abs(excess) > limit:
        failed.append("excess_nj")
    return dict(
        passed=not failed, reasons=failed, delta_ns=drift, delta_excess_nj=excess, budget_nj=limit
    )


def build(folder):
    root = read(ROOT / "evidence/review.json", REVIEW)
    headers = read(folder / "dwell.json", MANIFEST)
    check(
        headers["adapter"] == sha((ROOT / "dwell.py").read_bytes())
        and headers["plan"] == PIN
        and headers["failed"] == [],
        "changed or failed capture",
    )
    raw = batch(folder, headers["entries"], jobs())
    first = {r["cell"]["key"]: r for r in root["cases"]}
    levels = {str(h): [] for h in LENGTHS}
    pair = []
    for c in selected():
        key0 = c["key"]
        rows = [first[key0]]
        for h in LENGTHS:
            results = [analyze(c, ps, raw.pop(key(c, ps, h)), h) for ps in STEPS]
            row = compare(c, *results)
            row["half_ns"] = h
            levels[str(h)].append(row)
            rows.append(row)
        flags = [resolution(r) for r in rows]
        verdict = {str(h): f for h, f in zip((100, *LENGTHS), flags, strict=True)}
        pair.append(
            dict(
                key=key0,
                resolution=verdict,
                first_ns=next((int(h) for h, s in verdict.items() if s["passed"]), None),
                long_pair=compare_length(*rows[1:]),
            )
        )
    check(not raw, "unconsumed samples")
    return dict(
        schema="oeal.hu.fet.hold.v1",
        input_sha256=MANIFEST,
        primary_sha256=REVIEW,
        adapter=sha(Path(__file__).read_bytes()),
        levels=levels,
        checks=pair,
        counts={
            str(h): sum(c["resolution"][str(h)]["passed"] for c in pair) for h in (100, *LENGTHS)
        },
        agreeing=sum(c["long_pair"]["passed"] for c in pair),
        original=root["decision"],
        summary={k: summary(v) for k, v in levels.items()},
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", type=Path, default=ROOT / "evidence/dwell")
    cli.add_argument("--out", type=Path)
    cli.add_argument("--expect", type=Path)
    cli.add_argument("--csv-prefix", type=Path)
    args = cli.parse_args()
    report = build(args.raw)
    if args.out:
        write_json(args.out, report)
    if args.expect:
        check(
            json.dumps(json.loads(args.expect.read_bytes()), sort_keys=True, allow_nan=False)
            == json.dumps(report, sort_keys=True, allow_nan=False),
            "stale dwell rescore",
        )
    if args.csv_prefix:
        for h, cells in report["levels"].items():
            export_csv(Path(str(args.csv_prefix) + h + ".csv"), dict(cases=cells))
    print(json.dumps({k: report[k] for k in ("counts", "agreeing", "summary")}, indent=2))
