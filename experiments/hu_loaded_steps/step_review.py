"""Reconstruct the complete registered matrix from raw traces, with no silent exclusions."""

import argparse
import json
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from contrasts import compare
from independent import inspect, original, read_npz
from plan import (
    BY_KEY,
    LEVELS,
    PAIRS,
    PROFILES,
    RAW,
    REG,
    STUDY,
    Cell,
    all_trials,
    check,
    groups,
    pin,
    read,
    roles,
    trials,
)
from refine_drive import descriptor, execute, metadata

# isort: split
from common import write
from design import extract, sha
from protocol import bind_sources
from review import SCORES, paired_cost


def inventory(folder, local):
    manifest = read(folder / "manifest.json")
    expected = metadata()
    check(set(manifest) == set(expected) | {"files", "inherit", "local"}, "manifest shape")
    for k, v in expected.items():
        if k in ("python", "numpy", "scipy"):
            check(isinstance(manifest[k], str) and manifest[k], "missing environment")
        else:
            check(manifest[k] == v, "producer mismatch " + k)
    inherit = manifest["inherit"]
    check(type(inherit) is bool and (not inherit or local is None), "inherit setting")
    check(
        json.dumps(manifest["local"], sort_keys=True) == json.dumps(local, sort_keys=True),
        "local request",
    )
    seq = all_trials(local)
    files = manifest["files"]
    check(set(files) == {t.key for t in seq} and len(files) == len(seq), "unexpected trials")
    included = {"manifest.json"}
    for t in seq:
        row = files[t.key]
        inherited = t.inherited and inherit
        name = row["trace"]
        check(name in (t.key + ".npz", t.key + ".json"), "wrong filename")
        check(row == descriptor(t, name, row["sha256"], inherited), "unexpected origin or donor")
        if inherited:
            check(
                name == BY_KEY[t.key]["trace"] and row["sha256"] == BY_KEY[t.key]["sha256"],
                "wrong parent record",
            )
        else:
            included.add(name)
    check(
        {p.name for p in folder.iterdir() if p.name != "report.json"} == included,
        "unregistered file",
    )
    return files


def repeat_stop(t, folder, sources, files):
    bind_sources(sources)
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        if t.donor:
            source = files[t.donor.key]
            if source["origin"] == "local":
                shutil.copyfile(folder / source["trace"], target / source["trace"])
        key, actual = execute(t, sources=sources, folder=target, inherit=False, donors=files)
        check(key == t.key and actual == files[key], "unreproducible stop")
        return read(target / actual["trace"])


def verify_group(group, *, folder, sources, files):
    p, arm = group
    rows = {}
    loaded = {}
    for t in trials(p, arm):
        item = files[t.key]
        path = (RAW if item["origin"] == "#142" else folder) / item["trace"]
        pin(path, item["sha256"])
        row = dict(key=t.key, input=p.key, arm=arm, **item)
        if path.suffix == ".json":
            detail = repeat_stop(t, folder, sources, files)
            row.update(
                status="unavailable" if "unavailable" in detail else "domain_stop",
                detail=detail,
                **dict.fromkeys(SCORES, False),
            )
        else:
            z = read_npz(path, t.cell.n)
            donor = None if t.donor is None else loaded.get(t.donor.key)
            details = inspect(z, t, sources, donor)
            loaded[t.key] = z
            row.update(status="complete", **details)
        if t.inherited:
            original(row)
        rows[t.key] = row
    pairs = [compare(p, arm, n, roles(p, arm, n), rows, loaded) for n, _ in PAIRS]
    return list(rows.values()), pairs


def summarize(inputs, records, comparisons):
    rows = {row["key"]: row for row in records}
    pairs = {(r["input"], r["arm"], r["n"]): r for r in comparisons}
    check(
        len(rows) == len(records) and len(pairs) == len(comparisons) == 6 * len(inputs),
        "pair coverage",
    )

    def at(p, arm, n):
        return rows[Cell(p, arm, n).key]

    groups = {}
    summary = {}
    costs = []
    contrast = []
    losses = []
    local = inputs[0].key == "local"
    test = []
    for p in inputs:
        cohort = "local" if local else ("fresh" if p.fresh else "known")
        for n in LEVELS:
            base, candidate = [at(p, a, n) for a in PROFILES]
            costs.append(paired_cost(base, candidate))
            for k in ("joint_pass", "full_pass"):
                if base[k] and not candidate[k]:
                    losses.append(dict(input=p.key, gate=k, n=n))
        q = {}
        for arm in PROFILES:
            runs = [at(p, arm, n) for n in LEVELS]
            adjacent = [pairs[p.key, arm, n] for n, _ in PAIRS]
            end = adjacent[-1]
            gaps = [pair.get("peak_a") for pair in adjacent]
            q[arm] = dict(
                **{s: all(r[s] for r in runs) for s in SCORES},
                peaks_a=gaps,
                resolution_pass=end["resolution_pass"],
                increases=None
                if None in gaps
                else [PAIRS[i + 1][0] for i in range(2) if gaps[i + 1] > gaps[i]],
            )
            groups.setdefault(cohort, {}).setdefault(arm, {})[p.key] = q[arm]
        raw, pred = [q[a]["peaks_a"][-1] for a in PROFILES]
        complete = all(
            pairs[p.key, a, 4]["complete"]
            and (not pairs[p.key, a, 4]["diagnostic"] or pairs[p.key, a, 4]["available"])
            for a in PROFILES
        )
        contrast.append(
            dict(
                input=p.key,
                raw_a=raw,
                pred_a=pred,
                complete=complete,
                reduction=complete and pred < raw,
            )
        )
        if p.fresh or local:
            test.append(p.key)
    for arm in PROFILES:
        cases = {k: v for group in groups.values() for k, v in group[arm].items()}
        summary[arm] = dict(
            **{s: [k for k, v in cases.items() if v[s]] for s in (*SCORES, "resolution_pass")},
            increased=[k for k, v in cases.items() if v["increases"]],
            above_screen=[k for k, v in cases.items() if not v["resolution_pass"]],
        )
    attr = [x for x in comparisons if x["diagnostic"]]
    selected = [x for x in attr if x["arm"] == "raw_off" and x["n"] == 1]
    check(len(selected) == (1 if local else 3), "preselected attribution")
    check(len(test) == (1 if local else 12), "cost cohort")
    check(
        len(records) == (26 if local else STUDY["natural"] + STUDY["additional_replay"]),
        "registered size",
    )
    check(len(attr) == (6 if local else STUDY["diagnostic_pairs"]), "replay count")
    decisions = dict(
        sampled=len(summary["pred_off"]["joint_pass"]) == len(inputs)
        and not any(x["gate"] == "joint_pass" for x in losses),
        strict=len(summary["pred_off"]["full_pass"]) == len(inputs) and not losses,
        cost=all(q["cost_pass"] for q in costs if q["input"] in test),
        resolution={arm: not summary[arm]["above_screen"] for arm in PROFILES},
        history_dominant=all(
            q["available"] and q["replay"]["signed"]["screen"] == "words" for q in selected
        ),
        reduced=all(q["reduction"] for q in contrast if q["input"] in test),
        complete=all(row["status"] == "complete" for row in records),
    )
    return dict(
        groups=groups,
        cohorts=test,
        profiles=summary,
        costs=costs,
        losses=losses,
        contrast=contrast,
        decisions=decisions,
        incomplete=[r["key"] for r in records if r["status"] != "complete"],
    )


def inspect_all(folder, jobs=1, local=None):
    files = inventory(folder, local)
    schedule = groups(local)
    inputs = [p for p, arm in schedule if arm == PROFILES[0]]
    records = []
    comparisons = []
    with tempfile.TemporaryDirectory() as tmp:
        sources = Path(tmp) / "sources"
        extract(sources)
        fn = partial(verify_group, folder=folder, sources=sources, files=files)
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for result, pairs in pool.map(fn, schedule):
                records.extend(result)
                comparisons.extend(pairs)
    return dict(
        schema=STUDY["schema"],
        contract=REG,
        manifest=sha(folder / "manifest.json"),
        local=local,
        inputs=[
            dict(key=p.key, fixture=p.fixture, setup=p.setup, target_a=p.target) for p in inputs
        ],
        records=records,
        pairs=comparisons,
        **summarize(inputs, records, comparisons),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--input", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    cli.add_argument("--check", action="store_true", help="Check an existing report")
    args = cli.parse_args()
    report = inspect_all(args.folder, args.jobs, read(args.input) if args.input else None)
    out = args.folder / "report.json"
    if args.check:
        check(
            json.dumps(report, sort_keys=True, allow_nan=False)
            == json.dumps(read(out), sort_keys=True, allow_nan=False),
            "report mismatch",
        )
    else:
        check(not out.exists(), "report exists, use --check")
        write(out, report)
    print(len(report["records"]), "records", len(report["pairs"]), "pairs")
    print(report["decisions"])
