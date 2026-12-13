"""Reconstruct the paired files and decisions, then aggregate on physical inputs."""

import argparse
import io
import json
from pathlib import Path

import numpy as np
from design import (
    ARCHIVE,
    ARMS,
    HASH,
    PAIRS,
    PAST,
    PRIOR,
    SCORES,
    b,
    normalize,
    old,
    require,
    task_for,
)
from effects import summarize
from policy import calibration
from review_memory import (
    FLAGS,
    OUTPUT,
    command,
    describe,
    evaluate,
    full_compare,
    load_memory,
    measure,
    metrics,
    physics,
)
from run_factorial import owners, registered, sources
from run_memory import execute
from trajectory import check_map


def maxima(errors, extra):
    for name, x in extra.items():
        errors[name] = max(errors.get(name, 0.0), x)


def read(folder, key, t, item):
    require(
        set(item) == {"task", "owners", "size", "sha256"} and item["owners"] == owners(t),
        "sensor owner",
    )
    full_compare(item["task"], t.fields(), "task")
    raw = (folder / (key + ".npz")).read_bytes()
    require(len(raw) == item["size"] and b.sha(raw) == item["sha256"], "wrong wave")
    cols = (*OUTPUT, *FLAGS)
    names = [arm for arm, owner in owners(t).items() if arm == owner]
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        require(data.files == [a + "__" + k for a in names for k in cols], "column ordering")
        tables = {a: {k: data[a + "__" + k] for k in cols} for a in names}
    return {a: tables[owner] for a, owner in owners(t).items()}


def extra(summary, t, z):
    return dict(
        **summary,
        tail_error_a=summary["tail_q_a"] - t.target_a,
        tail_relative=summary["tail_q_a"] / t.target_a - 1,
        branch=check_map(t, z),
    )


def assess(t, tables, tune):
    scores = {}
    errors = {}
    for a, owner in owners(t).items():
        if owner != a:
            require(tables[a] is tables[owner], "duplicated current sample")
            scores[a] = scores[owner]
            continue
        sensor, gain = ARMS[a]
        task = task_for(t, sensor)
        z = tables[a]
        maxima(errors, physics(task, z))
        maxima(errors, command(task, z, "edge", 0.0 if gain == "off" else tune))
        row = describe(task, z, metrics(task, z))
        scores[a] = extra(dict(**row, energy=measure(task, z)), task, z)
    return scores, errors


def prior_sources():
    inventories = []
    for folder, expected in ((ARCHIVE, PAST), (old.PARENT, old.PARENT_RAW)):
        present = {p.stem for p in folder.glob("*.npz")}
        require(not present or present == set(expected), "partial inventory " + str(folder))
        inventories.append(bool(present))
    require(inventories[0] == inventories[1], "incomplete paired ancestry")
    return inventories[0]


def inherited(key, src, tune, with_files):
    errors = {}
    result = {}
    for prior in dict.fromkeys(PAIRS[key].values()):
        t = PRIOR[prior]
        if with_files:
            group = load_memory(ARCHIVE, prior, t, PAST[prior], src, tune)
        else:
            # The portable kit holds no NPZ archives. Reproduce all three controls,
            # including the dual parent needed to verify the old event and energy data.
            group = {p: execute(src, t, tune, p) for p in old.ORDER}
        scores, diag = evaluate(prior, t, group, tune[1])
        full_compare(normalize(scores), SCORES[prior], "#140 " + prior)
        maxima(errors, diag)
        result[prior] = {
            gain: extra(scores["scores"][gain], t, group[gain]) for gain in ("edge", "off")
        }
    return {a: result[PAIRS[key][sensor]][gain] for a, (sensor, gain) in ARMS.items()}, errors


def audit(folder, request=None):
    local = request is not None
    new = {"user": request} if local else registered()
    prior = {} if local else {k: PRIOR[k] for k in PAIRS}
    cases = {**prior, **new}
    raw = (folder / "manifest.json").read_bytes()
    entry = json.loads(raw)
    scope = "local" if local else "registered"
    require(
        entry["contract"] == HASH
        and entry["scope"] == scope
        and entry["level"] == "model_simulated"
        and entry["schema"] == "oeal.t3.hu-prediction.archive.v1"
        and entry["sources"] == sources(),
        "manifest",
    )
    require(set(entry["records"]) == set(new), "missing record")
    allowed = {k + ".npz" for k in new} | {"manifest.json", "review.json"}
    require(all(p.is_file() and p.name in allowed for p in folder.iterdir()), "extra input")
    with_files = False if local else prior_sources()
    src = b.sources()
    tune = {}
    check = []
    for hz in sorted({t.hz for t in cases.values()}):
        tune[hz], params = calibration(src, hz)
        if hz in {t.hz for t in new.values()}:
            check.append(dict(hz=hz, **params))
    full_compare(check, entry["calibration"], "calibration")
    rows = {}
    errors = {}
    ticks = traces = tests = 0
    for j, (key, t) in enumerate(cases.items(), 1):
        try:
            if key in prior:
                scores, diag = inherited(key, src, tune[t.hz], with_files)
            else:
                data = read(folder, key, t, entry["records"][key])
                scores, diag = assess(t, data, tune[t.hz][1])
            maxima(errors, diag)
            rows[key] = dict(scores=scores, parents=PAIRS.get(key))
            for a in dict.fromkeys(owners(t).values()):
                traces += 1
                ticks += t.ticks
                branch = scores[a]["branch"]
                if branch and branch["steps"]:
                    tests += branch["steps"]
                    maxima(errors, {"branch_a": branch["max_error_a"]})
        except (ValueError, TypeError, KeyError) as ex:
            raise ValueError(f"{key}: {ex}") from ex
        if j % 32 == 0:
            print(j, "stimuli verified", flush=True)
    splits, accept = summarize(rows, cases)
    return normalize(
        dict(
            schema="oeal.t3.hu-prediction.review.v1",
            contract=HASH,
            scope=scope,
            manifest=b.sha(raw),
            inputs=len(rows),
            traces=traces,
            ticks=ticks,
            transitions=tests,
            errors=errors,
            splits=splits,
            acceptance=accept,
            results=rows,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    result = audit(args.folder)
    target = args.folder / "review.json"
    if args.save:
        b.dump(target, result)
    else:
        full_compare(result, json.loads(target.read_bytes()))
    print(result["ticks"], result["transitions"], result["acceptance"])
