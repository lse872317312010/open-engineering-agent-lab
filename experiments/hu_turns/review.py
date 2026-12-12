"""Check three-turn evidence, with the original portable policy as a separate option."""

import argparse
import math
from pathlib import Path

import numpy as np
from turns import CONTRACT, CYCLE, PLAN, START, TICKS, check, read, sha, trials

# isort: split
from check_pairs import REPLAY, validate_record
from common import same_report


def events(c, z):
    # Independently enumerate the windows. Never restart them at a period boundary.
    err = np.abs(z["speed"] - 10 * c.direction)
    windows = np.lib.stride_tricks.sliding_window_view(err[620:], 200)
    rms = np.sqrt(np.mean(windows**2, axis=1))
    end = TICKS - len(rms)
    check(end == 819 and len(rms) == 40041, "wrong window endpoints")
    bad = z["phase"] >= 0.95
    bad[START:] |= err[START:] > 0.2
    bad[end:] |= rms > 0.12
    first = int(np.argmax(bad)) if bad.any() else None
    t0 = math.radians(c.setup["angle_deg"])
    periods = []
    for lo in range(0, TICKS, CYCLE):
        stop = lo + CYCLE
        block = rms[max(0, lo - end) : stop - end]
        k = stop - 1
        periods.append(
            dict(
                windows=len(block),
                rms=float(block.max()),
                end_tick=int(max(end, lo) + np.argmax(block)),
                peak=float(err[max(START, lo) : stop].max()),
                phase=float(z["phase"][lo:stop].max()),
                travel_deg=float(c.direction * math.degrees(z["theta"][k] - t0)),
                winding_c=float(z["winding"][k]),
            )
        )
        t0 = z["theta"][k]
    return first, periods


def validate(root, portable=False):
    report = read(root / "report.json")
    check(
        report["schema"] == PLAN["schema"]
        and report["contract"] == sha(CONTRACT)
        and report["evidence_level"] == "model_simulated",
        "wrong study",
    )
    rows = report["cases"]
    for c, r in zip(trials(), rows, strict=True):
        check(r["key"] == c.key and r["parent"] == c.parent, "wrong identity")
        f = root / (c.key + ".npz")
        check(sha(f) == r["sha256"], "waveform digest")
        with np.load(f, allow_pickle=False) as handle:
            z = dict(handle)
        validate_record(c, r, z)
        first, parts = events(c, z)
        same_report(r["periods"], parts)
        check(first == r["first_violation_tick"], "first violation")
        check(
            r["clock_avg_error_v"] <= 2e-10 and math.isfinite(r["absolute_time_avg_error_v"]),
            "clock audit",
        )
        check(r["passed"] == (first is None and r["late_deg"] >= 1080 and r["monotone"]), "gate")
        if c.plant_j_kg_m2 == 0.002:
            check(
                isinstance(r["prefix_differences"], list)
                and (portable or not r["prefix_differences"]),
                "one-turn anchor",
            )
        else:
            check(r["prefix_differences"] is None, "inertia sensitivity is not a prefix test")
    check(report["grid_pass"] == all(r["passed"] for r in rows), "joint decision")
    print("Independently checked", len(rows), "cases;", sum(r["passed"] for r in rows), "passed")
    return report


def compare(actual, reference, portable=False):
    if not portable:
        check(actual == reference, "exact replay mismatch")
        print("Exact match of all raw hashes, waveforms, and decisions")
        return
    for a, b in zip(actual["cases"], reference["cases"], strict=True):
        for k in REPLAY["flags"] + ["key"]:
            check(a[k] == b[k], a["key"] + " changed " + k)
        for k, tol in REPLAY["max_abs"].items():
            check(abs(a[k] - b[k]) <= tol, a["key"] + " changed " + k)
        if a["arrays"] != b["arrays"]:
            print(
                "Raw channels differ",
                a["key"],
                [k for k in a["arrays"] if a["arrays"][k] != b["arrays"][k]],
            )
    check(actual["grid_pass"] == reference["grid_pass"], "portable joint decision")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--expected", type=Path)
    cli.add_argument("--portable", action="store_true")
    args = cli.parse_args()
    check(not args.portable or args.expected, "portable requires reference")
    actual = validate(args.root, args.portable)
    if args.expected:
        compare(actual, validate(args.expected), args.portable)
