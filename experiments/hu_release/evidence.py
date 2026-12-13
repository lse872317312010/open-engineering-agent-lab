"""Rebuild every decision and list reversals against its own matched input."""

import argparse
import io
import json
from pathlib import Path

import numpy as np
from basis import (
    BASE_REVIEW,
    CFG,
    HASH,
    HERE,
    NUM,
    PARENT,
    POLICIES,
    REGISTRY,
    STUDY,
    b,
    grid,
    prior,
    require,
)
from independent import command, physics
from measure import metrics
from policy import calibration, local_limit
from reference import field


def load(root, key, t, item):
    path = root / (key + ".npz")
    require(item["task"] == t.fields(), "task coordinates")
    buf = path.read_bytes()
    require(item["size"] == len(buf) and b.sha(buf) == item["sha256"], "wave hash")
    with np.load(io.BytesIO(buf), allow_pickle=False) as archive:
        require(len(archive.files) == len(set(archive.files)) == 164, "raw channel count")
        result = {p: {} for p in POLICIES}
        for name in archive.files:
            policy, column = name.split("__")
            result[policy][column] = archive[name]
    return result


def full_compare(actual, reference, path="review"):
    if type(reference) is float:
        require(
            type(actual) is float
            and abs(reference - actual) <= NUM["reproduction_rel"] * max(1, abs(reference)),
            path,
        )
    elif type(reference) is dict:
        require(type(actual) is dict and actual.keys() == reference.keys(), path)
        for k, x in reference.items():
            full_compare(actual[k], x, path + "." + k)
    elif type(reference) is list:
        require(type(actual) is list and len(actual) == len(reference), path)
        for j, (a, v) in enumerate(zip(actual, reference, strict=True)):
            full_compare(a, v, path + f"[{j}]")
    else:
        require(type(actual) is type(reference) and actual == reference, path)


def baseline(src, key, t, z, score):
    from simulate import trace

    folder = PARENT / "evidence"
    if key in REGISTRY:
        full_compare(
            json.loads(json.dumps(score, allow_nan=False)), BASE_REVIEW[key], "prior scores"
        )
    if key in REGISTRY and (folder / (key + ".npz")).is_file():
        original = prior.read_record(folder, key, t, REGISTRY[key])
    else:
        # A lightweight kit includes the pinned upstream producer, hashes and
        # decisions. Rebuild the original path without the command adapter.
        original = trace(src, t)
    peak = 0.0
    for k, values in original.items():
        if values.dtype.kind != "f":
            require(np.array_equal(z[k], values), "baseline clocks")
            continue
        diff = float(max(abs(z[k] - values)))
        if k.startswith("duty"):
            tol = b.BUDGET["duty_abs"]
        elif k.startswith(("pending", "u", "v", "mem")):
            tol = NUM["initial_v"]
        else:
            tol = NUM["parent_a"]
            peak = max(peak, diff)
        require(diff <= tol, "prior wave: " + k)
    return peak


def agreement(tables, t):
    track = tables["track"]

    def same_until(z, n, limit):
        for key in ("end", "mid", "i", "raw", "seen"):
            require(
                np.max(abs(field(z, key)[:n] - field(track, key)[:n])) <= limit,
                "different pre-trigger current",
            )
        for key in ("pending", "mem", "u1", "u2", "v0", "v1"):
            require(
                np.max(abs(field(z, key)[:n] - field(track, key)[:n])) <= NUM["initial_v"],
                "different pre-trigger command",
            )

    for policy in ("bounded", "edge"):
        z = tables[policy]
        active = np.flatnonzero(z["trigger"])
        n = int(active[0]) if len(active) else t.ticks
        require(n >= t.release, "early activation")
        same_until(z, t.release, NUM["same_pulse_a"])
        same_until(z, n, NUM["pretrigger_a"])
    if tables["bounded"]["trigger"][-1]:
        require(
            np.array_equal(tables["bounded"]["trigger"], tables["edge"]["trigger"]), "lost priority"
        )
        for key in track:
            require(np.array_equal(tables["bounded"][key], tables["edge"][key]), "same latch drift")


def describe(t, z, metric):
    s = metric["short"]
    active = np.flatnonzero(z["trigger"])
    one = np.flatnonzero(z["horizon"] == 1)
    end = abs(field(z, "end"))
    first = int(active[0]) if active.size else None
    leave = np.flatnonzero(end[t.release :] > CFG["recovery_band_a"])
    h = int(one[0]) if one.size else None
    return dict(
        **s,
        clipped=metric["clipped"],
        clipped_return=metric["clipped_after_release"],
        peak_request_v=metric["peak_request_v"],
        peak_applied_v=metric["peak_applied_v"],
        peak_current_a=metric["peak_a"],
        feedback_error_a=metric["feedback_error_a"],
        oracle_ticks=metric["witness"]["physical_zero_witness_ticks"],
        minimum_two_v=metric["constant_tick_min_two_v"],
        trigger=int(z["trigger"][-1]),
        first_active=first,
        peak_horizon=int(max(z["horizon"])),
        one_tick=int(one.size),
        outside_one=int(np.sum(end[one] > CFG["recovery_band_a"])),
        first_one=h,
        first_one_end_a=float(end[h]) if h is not None else None,
        one_peak_a=float(max(end[one])) if h is not None else None,
        last_outside_tick=int(leave[-1] + 1)
        if leave.size
        else (0 if s["release_a"] > CFG["recovery_band_a"] else None),
    )


def counts(flag):
    return dict(
        improved=sum(v == 1 for v in flag),
        regressed=sum(v == -1 for v in flag),
        same=sum(v == 0 for v in flag),
    )


def summary(rows, ids):
    n = len(ids)
    policies = {}
    comparisons = {}
    for mode in POLICIES:
        outcomes = [rows[k][mode] for k in ids]
        policies[mode] = dict(
            delivery=sum(v["delivery"] for v in outcomes),
            recovered=sum(v["recovered"] for v in outcomes),
            joint=sum(v["joint"] for v in outcomes),
            triggers=[sum(v["trigger"] == i for v in outcomes) for i in range(3)],
            one_count=sum(v["one_tick"] for v in outcomes),
            one_exit=sum(v["outside_one"] for v in outcomes),
        )
    for candidate, against in STUDY["comparison"]:
        r = {}
        for gate in ("delivery", "recovered", "joint"):
            r[gate] = counts(
                [int(rows[k][candidate][gate]) - int(rows[k][against][gate]) for k in ids]
            )
        r["full"] = n > 0 and policies[candidate]["joint"] == n
        r["partial"] = not r["full"] and r["joint"]["improved"] > 0 and r["joint"]["regressed"] == 0
        comparisons[candidate + "-" + against] = r
    return dict(n=n, policies=policies, against=comparisons)


def audit(folder, cases=None):
    scope = "registered" if cases is None else "local"
    if cases is None:
        cases = grid()
    manifest = (folder / "manifest.json").read_bytes()
    doc = json.loads(manifest)
    require(
        doc["contract"] == HASH
        and doc["schema"] == "oeal.t3.hu-release.archive.v1"
        and doc["scope"] == scope
        and doc["level"] == "model_simulated",
        "protocol or scope",
    )
    require(
        doc["sources"]
        == {k: b.sha((HERE / k).read_bytes()) for k in ("policy.py", "run_release.py", "basis.py")},
        "producer source changed",
    )
    require(doc["records"].keys() == cases.keys(), "case inventory drift")
    valid = {k + ".npz" for k in cases} | {"manifest.json", "review.json"}
    require(all(p.is_file() and p.name in valid for p in folder.iterdir()), "unexpected file")
    src = b.sources()
    tuning = {}
    checks = []
    for hz in sorted({t.hz for t in cases.values()}):
        tuning[hz], params = calibration(src, hz)
        checks.append(dict(hz=hz, **params))
    full_compare(checks, doc["calibration"], "tuning")
    reductions = {}
    for t in cases.values():
        if (t.hz, t.scale) not in reductions:
            reductions[t.hz, t.scale] = local_limit(src, t, tuning[t.hz])
    full_compare(list(reductions.values()), doc["reductions"], "single-tick reduction")
    errors = {}
    records = {}
    for i, (key, t) in enumerate(cases.items(), start=1):
        try:
            group = load(folder, key, t, doc["records"][key])
            rows = {}
            for p, z in group.items():
                residual = physics(t, z)
                residual.update(command(t, z, p, tuning[t.hz][1]))
                raw = metrics(t, z)
                if p == "dual":
                    residual["parent_a"] = baseline(src, key, t, z, raw)
                rows[p] = describe(t, z, raw)
                for name, err in residual.items():
                    errors[name] = max(err, errors.get(name, 0.0))
            agreement(group, t)
            records[key] = rows
        except (ValueError, KeyError, TypeError) as e:
            raise ValueError(f"{key}: {e}") from e
        if i % 50 == 0:
            print(i, "quadruples audited", flush=True)
    splits = {}
    for name in sorted({t.group for t in cases.values()}):
        splits[name] = [k for k, t in cases.items() if t.group == name]
    if scope == "registered":
        splits["parent_large"] = [
            k for k, t in cases.items() if t.group != "fresh" and abs(t.target_a) >= 5
        ]
        splits["parent_small"] = [
            k for k, t in cases.items() if t.group != "fresh" and abs(t.target_a) < 5
        ]
        require(
            len(splits["parent_large"]) == 138 and len(splits["parent_small"]) == 82,
            "prior amplitude strata",
        )
    report = dict(
        schema="oeal.t3.hu-release.review.v1",
        contract=HASH,
        scope=scope,
        manifest=b.sha(manifest),
        ticks=sum(t.ticks for t in cases.values()) * len(POLICIES),
        errors=errors,
        splits={g: summary(records, ids) for g, ids in splits.items()},
        results=records,
    )
    return json.loads(json.dumps(report, allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    report = audit(args.directory)
    path = args.directory / "review.json"
    if args.save:
        b.dump(path, report)
    else:
        full_compare(report, json.loads(path.read_bytes()))
    print(len(report["results"]), "inputs,", report["ticks"], "ticks verified")


if __name__ == "__main__":
    main()
