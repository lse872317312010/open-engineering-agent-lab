"""Re-score every archived waveform and compare only the registered pairs."""

import argparse
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
from ports import FIELDS, check_ticks
from study import CONTRACT, PARENT, PLAN, check, matrix, read, sha, v77, write

# isort: split
from common import same_report
from inspect_timing import MASK, REPLAY, check_record
from verify_pairs import effect

PAIRS = (("anchor", "series"), ("series", "both"), ("both", "feedback"), ("delayed", "feedback"))
METRICS = (
    "worst_rms_rad_s",
    "current_rms_a",
    "event_rms_a",
    "peak_phase_a",
    "min_bus_v",
    "max_bus_v",
    "peak_drop_v",
    "conduction_j",
    "switching_j",
    "device_j",
    "dc_draw_j",
    "terminal_j",
    "peak_junction_c",
    "copper_energy_j",
)


def audit_one(c, r, z, portable):
    check(r["source"] == c.source, "source")
    old = {k: v for k, v in r["arrays"].items() if k not in FIELDS}
    prev = PARENT[c.source]["arrays"]
    check(set(old) == set(prev) and len(old) == 87, "parent schema")
    delta = sorted(k for k, v in prev.items() if old[k] != v)
    check(r["parent_differences"] == delta, "parent hash delta")
    if c.arm == "anchor":
        check(portable or not delta, "non-identical anchor")
    check(r["missed_count"] == (1569 if c.arm == "delayed" else 0), "deadline count")
    check(r["ties"] == (507 if c.arm == "delayed" else 0), "ties")
    check(
        all(z[k].shape == (40860,) and z[k].dtype == np.dtype("<f8") for k in FIELDS),
        "thermal schema",
    )
    for k, v in v77.raw_hashes({k: z[k] for k in FIELDS}).items():
        check(r["arrays"][k] == v, "unbound " + k)
    for k, v in check_ticks(c.arm, z).items():
        same_report(r[k], v, k)
    check(abs(r["dc_draw_j"] - r["terminal_j"] - r["device_j"]) <= 2e-7, "energy balance")
    check(0 <= r["mean_error_w"] <= 2e-8 and 0 <= r["port_error_w"] <= 2e-9, "terminal balance")
    return check_record(
        c, {**r, "arrays": old}, {k: v for k, v in z.items() if k not in FIELDS}, portable
    )


def results(cells, rows):
    by = {r["key"]: r for r in rows}
    check(len(by) == 40, "all profiles")
    comparisons = []
    for c in cells:
        if c.arm != "feedback" or c.n != 2:
            continue
        for a, b in PAIRS:
            x, y = [
                [by[replace(c, n=n, arm=p, profile=PLAN["profiles"][p][0]).key] for n in (1, 2)]
                for p in (a, b)
            ]
            metrics = {k: effect([r[k] for r in x], [r[k] for r in y]) for k in METRICS}
            comparisons.append(dict(a=x[1]["key"], b=y[1]["key"], metrics=metrics))
    check(len(comparisons) == 16, "comparison grid")
    return dict(comparisons=comparisons, event_ticks=int(MASK.sum()), cases=rows)


def validate(folder, portable=False):
    doc = read(folder / "report.json")
    for k, v in (
        ("schema", PLAN["schema"]),
        ("contract", sha(CONTRACT)),
        ("evidence_level", PLAN["evidence_level"]),
    ):
        check(doc[k] == v, "contract " + k)
    cells = matrix()
    rows = []
    for c, r in zip(cells, doc["cases"], strict=True):
        path = folder / (c.key + ".npz")
        check(r["trace"] == path.name and sha(path) == r["sha256"], "waveform SHA")
        with np.load(path, allow_pickle=False) as f:
            rms = audit_one(c, r, dict(f), portable)
        rows.append({**r, "event_rms_a": rms})
    for arm in PLAN["profiles"]:
        group = [r for r in rows if r["arm"] == arm]
        print(
            arm,
            "physical",
            sum(r["passed"] for r in group),
            "joint",
            sum(r["joint_pass"] for r in group),
        )
    return results(cells, rows)


def compare(actual, expected, portable):
    if not portable:
        check(actual == expected, "exact device replay")
        print("All 93 raw channels per run, 40 waveforms and 16 two-grid comparisons identical")
        return
    for a, b in zip(actual["cases"], expected["cases"], strict=True):
        for k in REPLAY["flags"] + ["key", "timing_pass", "joint_pass", "missed_count", "ties"]:
            check(a[k] == b[k], "changed " + a["key"] + " " + k)
        for k in v77.CLOCK_KEYS:
            check(a["arrays"][k] == b["arrays"][k], "different clock")
        for k, tol in REPLAY["max_abs"].items():
            check(math.isclose(a[k], b[k], abs_tol=tol, rel_tol=0), "outside parent envelope " + k)
        delta = [k for k, v in a["arrays"].items() if b["arrays"][k] != v]
        if delta:
            print("raw digest differences", a["key"], delta)
    for a, b in zip(actual["comparisons"], expected["comparisons"], strict=True):
        for k, info in a["metrics"].items():
            if info["direction"] != b["metrics"][k]["direction"]:
                print("resolution differs", a["a"], a["b"], k, info["direction"])


def summary(data):
    return {k: v for k, v in data.items() if k != "cases"} | {
        "event_rms_a": {r["key"]: r["event_rms_a"] for r in data["cases"]}
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--expected", type=Path)
    cli.add_argument("--portable", action="store_true")
    cli.add_argument("--save", type=Path)
    args = cli.parse_args()
    check(not args.portable or args.expected, "portable requires reference")
    observed = validate(args.folder, args.portable)
    if args.save:
        write(args.save, summary(observed))
    if args.expected:
        golden = validate(args.expected)
        check(summary(golden) == read(args.expected / "effects.json"), "registered evidence")
        compare(observed, golden, args.portable)
