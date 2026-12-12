"""Re-score the delivered traces, enforce matched identities, and check replay drift."""

import argparse
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
from clock_check import COUNT, reference, schedule
from timing import (
    ADC_KEYS,
    BASE,
    CLOCK_KEYS,
    CONTRACT,
    DRIVE_KEYS,
    PLAN,
    PROFILES,
    check,
    matrix,
    raw_hashes,
    read,
    sha,
    write,
)

# isort: split
from check_pairs import REPLAY, validate_record
from common import same_report
from probe_check import bounds
from review import events
from verify_pairs import METRICS, effect

EXTRAS = {"owner", "slot", "latch_a", "latch_b", "latch_c"}
PAIRS = (
    ("fixed", "adc"),
    ("fixed", "late"),
    ("adc", "joint"),
    ("late", "joint"),
    ("joint", "early"),
)
SCHEDULE = reference("joint")
# Apply one common evaluation mask to all arms including the on-time arms.
MASK = np.convolve(SCHEDULE["missed"], np.ones(5, dtype=int))[:COUNT] > 0


def check_record(c, r, z, portable=False):
    check(r["key"] == c.key and r["original"] == c.original, "identity")
    check(set(z) == DRIVE_KEYS | set(ADC_KEYS) | set(CLOCK_KEYS) | EXTRAS, "tick channel set")
    drive = {k: z[k] for k in DRIVE_KEYS}
    validate_record(c, r, drive)
    first, parts = events(c, z)
    same_report(r["periods"], parts)
    check(r["first_violation_tick"] == first, "first violation")
    check(r["passed"] == (first is None and r["late_deg"] >= 1080 and r["monotone"]), "physical")
    check(r["clock_avg_error_v"] <= 2e-10, "volt-second audit")
    bounds(r["probe"])
    schedule(c.profile, z)
    original = BASE[c.original]["arrays"]
    check(original.keys() <= r["arrays"].keys(), "missing parent channels")
    if c.profile == "fixed":
        delta = sorted(k for k, v in original.items() if r["arrays"][k] != v)
        check(r["baseline_differences"] == delta and (portable or not delta), "parent digest")
    else:
        check(r["baseline_differences"] is None, "false parent claim")
    for name in CLOCK_KEYS + ADC_KEYS:
        check(z[name].shape == (COUNT,) and np.isfinite(z[name]).all(), "invalid " + name)
        check(raw_hashes({name: z[name]})[name] == r["arrays"][name], "unbound " + name)
    held = z["missed"] == 1
    check(np.array_equal(z["owner"], np.arange(COUNT) - held), "wrong register owner")
    check(np.array_equal(z["slot"], held + 1), "wrong slot")
    changed = np.zeros(COUNT, dtype=bool)
    for p in "abc":
        compare = z["u1" + p].copy()
        compare[held] = z["u2" + p][np.flatnonzero(held) - 1]
        check(np.array_equal(z["latch_" + p], compare), "wrong active register")
        changed |= compare != z["u1" + p]
    delta = z["slack_ns"]
    observed = dict(
        missed_count=int(held.sum()),
        changed_count=int(changed.sum()),
        first_miss=int(np.argmax(held)) if held.any() else None,
        timing_pass=bool((delta > 0).all()),
        ties=int(np.count_nonzero(delta == 0)),
        min_slack_ns=int(min(delta)),
        min_adc_margin_ns=int(np.min(22500 + z["release_ns"][1:] - z["jitter_ns"][1:])),
    )
    for k, v in observed.items():
        check(r[k] == v, "clock verdict " + k)
    check(r["joint_pass"] == (r["timing_pass"] and r["passed"]), "joint decision")
    err2 = z["id"] ** 2 + (z["iq"] - np.repeat(z["ref"], 20)) ** 2
    same_report(r["max_error_a"], float(np.sqrt(err2.max())))
    post = float(np.sqrt(err2[MASK].mean()))
    same_report(r["affected_rms_a"], post if held.any() else None)
    check(r["affected_ticks"] == (int(MASK.sum()) if held.any() else 0), "event count")
    return post


def rescue(a, b):
    # Clock inputs differ, but all physical/controller and capture channels must agree.
    skip = {"release_ns", "compute_ns", "slack_ns"}
    check(set(a) == set(b) and len(a) == 87, "response schema")
    return all(v == b[k] for k, v in a.items() if k not in skip)


def verdicts(cells, rows, post):
    by = {r["key"]: r for r in rows}
    check(len(by) == len(cells) == 40 and set(by) == {c.key for c in cells}, "incomplete grid")
    recovery = {}
    comparisons = []
    for c in cells:
        if c.profile != "joint":
            continue
        a = by[replace(c, profile="adc").key]
        b = by[replace(c, profile="early").key]
        check(by[c.key]["missed_count"] > 0 and not by[c.key]["joint_pass"], "miss not enforced")
        recovery[b["key"]] = bool(b["joint_pass"] and rescue(a["arrays"], b["arrays"]))
        if c.n != 2:
            continue

        def both(profile, cell=c):
            return [by[replace(cell, n=n, profile=profile).key] for n in [1, 2]]

        def values(group, k):
            return [post[r["key"]] if k == "event_rms_a" else r[k] for r in group]

        for left, right in PAIRS:
            x, y = both(left), both(right)
            metrics = {k: effect(values(x, k), values(y, k)) for k in (*METRICS, "event_rms_a")}
            comparisons.append(dict(a=x[1]["key"], b=y[1]["key"], metrics=metrics))
    check(len(comparisons) == 20 and len(recovery) == 8, "comparison coverage")
    return dict(
        recovery=recovery,
        all_recovered=all(recovery.values()),
        event_ticks=int(MASK.sum()),
        event_rms_a=post,
        comparisons=comparisons,
    )


def validate(folder, portable=False):
    doc = read(folder / "report.json")
    check(
        doc["contract"] == sha(CONTRACT)
        and doc["schema"] == PLAN["schema"]
        and doc["evidence_level"] == "model_simulated",
        "contract mismatch",
    )
    cells = matrix()
    post = {}
    for c, r in zip(cells, doc["cases"], strict=True):
        p = folder / (c.key + ".npz")
        check(r["trace"] == p.name and sha(p) == r["sha256"], "waveform mismatch")
        with np.load(p, allow_pickle=False) as f:
            post[c.key] = check_record(c, r, dict(f), portable)
    summary = verdicts(cells, doc["cases"], post)
    for profile in PROFILES:
        group = [r for r in doc["cases"] if r["profile"] == profile]
        print(
            profile,
            "physical",
            sum(v["passed"] for v in group),
            "joint",
            sum(v["joint_pass"] for v in group),
        )
    print("strict recovery", sum(summary["recovery"].values()), "/", len(summary["recovery"]))
    return doc, summary


def compare(actual, expected, portable):
    if not portable:
        check(actual == expected, "exact reproduction")
        print("All raw arrays, waveforms, timing records and decisions identical")
        return
    for a, b in zip(actual[0]["cases"], expected[0]["cases"], strict=True):
        for k in REPLAY["flags"] + [
            "key",
            "timing_pass",
            "joint_pass",
            "missed_count",
            "min_slack_ns",
        ]:
            check(a[k] == b[k], a["key"] + " changed " + k)
        for k in CLOCK_KEYS:
            check(a["arrays"][k] == b["arrays"][k], "schedule differs")
        for k, tol in REPLAY["max_abs"].items():
            check(math.isclose(a[k], b[k], abs_tol=tol, rel_tol=0), a["key"] + " changed " + k)
        changed = [k for k, v in a["arrays"].items() if b["arrays"][k] != v]
        if changed:
            print("different raw hashes", a["key"], changed)
    check(actual[1]["recovery"] == expected[1]["recovery"], "different recovery decisions")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--expected", type=Path)
    cli.add_argument("--portable", action="store_true")
    cli.add_argument("--save", type=Path)
    args = cli.parse_args()
    check(not args.portable or args.expected, "portable replay requires reference")
    actual = validate(args.folder, args.portable)
    if args.save:
        write(args.save, actual[1])
    if args.expected:
        golden = validate(args.expected)
        check(golden[1] == read(args.expected / "effects.json"), "reference effects")
        compare(actual, golden, args.portable)
    check(actual[1]["all_recovered"], "one or more recovery attempts failed")
