"""Read the saved records afresh. Decisions are independent of the run console."""

import math
import re
import sys
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
from worker import (
    BASE,
    FIELDS,
    REF,
    ROOT,
    cases,
    check,
    device_metrics,
    plan,
    read,
    sha,
    v77,
    write,
)

# isort: split
from check_pairs import REPLAY, validate_record
from clock_check import schedule
from common import same_report
from review import events
from verify_pairs import effect


def record(c, r, z, portable):
    check(r["key"] == c.key and r["original"] == c.original, "case name")
    check(r["trace"] == c.key + ".npz", "filename")
    check(all(r[k] == v for k, v in asdict(c).items()), "axes")
    ref = REF[BASE[c.direction, c.inner, c.n].key]
    hashes = r["arrays"]
    check(len(hashes) == 93 and set(hashes) == set(ref["arrays"]), "raw schema")
    for k, (dtype, count, h) in hashes.items():
        check(
            dtype == ref["arrays"][k][0] and count > 0 and re.fullmatch("[a-f0-9]{64}", h),
            "raw digest " + k,
        )
    if c.anchor78:
        delta = sorted(k for k, v in ref["arrays"].items() if hashes[k] != v)
        check(r["reference_differences"] == delta and (portable or not delta), "v78 anchor")
        for k in v77.CLOCK_KEYS:
            check(hashes[k] == ref["arrays"][k], "v78 clock")
        if not portable:
            check(r["sha256"] == ref["sha256"], "v78 waveform")
    else:
        check(r["reference_differences"] is None, "false anchor")
    bound = set(FIELDS + v77.CLOCK_KEYS + v77.ADC_KEYS)
    check(
        set(z) == bound | v77.DRIVE_KEYS | {"slot", "owner", "latch_a", "latch_b", "latch_c"},
        "columns",
    )
    for k in bound:
        check(z[k].shape == (40860,) and np.isfinite(z[k]).all(), "shape " + k)
        check(v77.raw_hashes({k: z[k]})[k] == hashes[k], "unbound " + k)
    bare = {k: v for k, v in hashes.items() if k not in FIELDS}
    validate_record(c, {**r, "arrays": bare}, {k: z[k] for k in v77.DRIVE_KEYS})
    check(
        abs(z["theta"][0] - math.radians(c.initial_mdeg / 1000) - c.direction * 9 * 5e-5) < 1e-5,
        "wrong mechanical origin",
    )
    first, parts = events(c, z)
    same_report(r["periods"], parts)
    check(r["first_violation_tick"] == first, "first failure")
    check(r["passed"] == (first is None and r["late_deg"] >= 1080 and r["monotone"]), "physical")
    check(r["clock_avg_error_v"] <= 2e-10, "volt-seconds")
    v77.probe_check.bounds(r["probe"])
    schedule(c.profile, z)
    missed = z["slack_ns"] <= 0
    check(np.array_equal(z["owner"], np.arange(40860) - missed), "owner")
    check(np.array_equal(z["slot"], 1 + missed), "slot")
    check(len(r["initial_word"]) == 3, "init")
    changed = np.zeros(40860, dtype=bool)
    for p, init in zip("abc", r["initial_word"], strict=True):
        check(isinstance(init, int) and 0 <= init <= 4096, "initial compare")
        prior = np.r_[init, z["u2" + p][:-1]]
        held = np.where(missed, prior, z["u1" + p])
        check(np.array_equal(held, z["latch_" + p]), "PWM " + p)
        changed |= held != z["u1" + p]
    check(r["changed_count"] == int(changed.sum()), "changed")
    check(r["missed_count"] == int(missed.sum()) and r["ties"] == sum(z["slack_ns"] == 0), "ties")
    check(
        r["timing_pass"] == (not missed.any())
        and r["joint_pass"] == (r["passed"] and r["timing_pass"]),
        "joint",
    )
    for k, v in {**v77.metrics(z), **device_metrics(c, z)}.items():
        same_report(r[k], v, k)
    check(abs(r["dc_draw_j"] - r["terminal_j"] - r["device_j"]) <= 2e-7, "energy balance")
    check(0 <= r["mean_error_w"] <= 2e-8 and 0 <= r["port_error_w"] <= 2e-9, "power balance")


def comparisons(cells, rows, sweep):
    by = {r["key"]: r for r in rows}
    check(len(by) == len(rows) == len(cells) and set(by) == {c.key for c in cells}, "unpaired")
    pairs = []

    def pair(axis, a, b):
        left, right = ([by[replace(t, n=n).key] for n in (1, 2)] for t in (a, b))
        for k in v77.CLOCK_KEYS:
            check(
                all(r["arrays"][k] == left[0]["arrays"][k] for r in left + right),
                "mismatched input",
            )
        metrics = {k: effect([r[k] for r in left], [r[k] for r in right]) for k in plan["metrics"]}
        pairs.append(
            dict(
                axis=axis,
                baseline=[r["key"] for r in left],
                candidate=[r["key"] for r in right],
                eligible=all(r["joint_pass"] for r in left + right),
                metrics=metrics,
            )
        )

    for c in cells:
        if c.n != 2:
            continue
        if c.inner == "pi":
            pair("inner", c, replace(c, inner="hu_dual"))
        if not sweep or c.resistance != "typ45":
            continue
        if c.initial_mdeg != 142150:
            pair("angle", replace(c, initial_mdeg=142150), c)
        else:
            pair("resistance", replace(c, resistance="p6"), c)
            for model in ("typ80", "max45"):
                pair("resistance", c, replace(c, resistance=model))
    check(len(pairs) == (50 if sweep else 1), "contrast count")
    return pairs


def refusal(f, *args):
    try:
        f(*args)
    except (ValueError, AssertionError, RuntimeError):
        return
    raise ValueError("invalid record accepted")


def controls(c, r, z, portable):
    for bad in [
        dict(initial_mdeg=c.initial_mdeg + 1),
        dict(inner="wrong"),
        dict(joint_pass=not r["joint_pass"]),
        dict(arrays={**r["arrays"], "leg_ohm": ["<f8", 40860, "0" * 64]}),
    ]:
        refusal(record, c, {**r, **bad}, z, portable)
    for leg in [np.roll(z["leg_ohm"], 1), np.full(40860, z["leg_ohm"][0])]:
        refusal(device_metrics, c, {**z, "leg_ohm": leg})
    refusal(record, c, r, {**z, "theta": z["theta"] + 0.25}, portable)
    refusal(record, c, r, {**z, "latch_a": z["latch_a"] ^ 1}, portable)
    refusal(comparisons, [c], [], False)


def validate(folder, req, portable):
    d = read(folder / "report.json")
    check(
        d["contract_sha256"] == sha(ROOT / "contract.json")
        and d["model_sha256"] == plan["kit_sha256"]
        and d["paper"] == plan["paper"],
        "protocol",
    )
    check(d["schema"] == plan["schema"] and d["evidence_level"] == "model_simulated", "level")
    check(d["clock_sha256"] == req["clock_sha256"] and d["settings"] == req["settings"], "request")
    if d["clock_sha256"]:
        check(sha(folder / "clock.csv") == d["clock_sha256"], "schedule source")
    selected = cases(req)
    rows = d["cases"]
    for i, (c, r) in enumerate(zip(selected, rows, strict=True)):
        path = folder / (c.key + ".npz")
        check(sha(path) == r["sha256"], "waveform digest " + c.key)
        with np.load(path, allow_pickle=False) as f:
            z = dict(f)
        record(c, r, z, portable)
        if not i:
            controls(c, r, z, portable)
    effects = comparisons(selected, rows, not req["settings"])
    return dict(**d, comparisons=effects)


def compare(d, expected, portable):
    if not portable:
        check(d == expected, "nonidentical local replay")
        return
    for key in ("contract_sha256", "clock_sha256", "model_sha256", "settings", "paper"):
        check(d[key] == expected[key], "study identity")
    for a, b in zip(d["cases"], expected["cases"], strict=True):
        for key in [*REPLAY["flags"], "key", "joint_pass", "timing_pass", "missed_count", "ties"]:
            check(a[key] == b[key], "gate drift " + a["key"] + " " + key)
        for k in v77.CLOCK_KEYS:
            check(a["arrays"][k] == b["arrays"][k], "clock drift")
        for k, tol in REPLAY["max_abs"].items():
            check(math.isclose(a[k], b[k], rel_tol=0, abs_tol=tol), "outside portable range " + k)
        delta = [k for k, v in a["arrays"].items() if b["arrays"][k] != v]
        if delta:
            print("raw drift", a["key"], delta)
    for a, b in zip(d["comparisons"], expected["comparisons"], strict=True):
        for key in ["baseline", "candidate", "eligible", "axis"]:
            check(a[key] == b[key], "pair drift")
        for k, v in a["metrics"].items():
            if v["direction"] != b["metrics"][k]["direction"]:
                print("direction drift", a["candidate"], k)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    request = read(ROOT / "request.json")
    portable = request["portable"]
    d = validate(out, request, portable)
    dest = out / "review.json"
    if dest.exists():
        check(d == read(dest), "stale review")
    if request["expect"]:
        compare(d, read(Path(request["expect"])), portable)
    if not dest.exists():
        write(dest, d)
    print(
        "model_simulated",
        len(d["cases"]),
        "records",
        len(d["comparisons"]),
        "contrasts",
        sum(r["joint_pass"] for r in d["cases"]),
        "joint passes",
        dest,
    )
