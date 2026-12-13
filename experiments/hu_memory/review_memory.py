"""Audit raw trajectories, exposure, preconditions and signed comparator moves."""

import argparse
import importlib
import io
import json
from pathlib import Path

import numpy as np
from frozen import FROZEN, ORDER, PARENT, PARENT_RAW, PARENT_REVIEW, b, grid, require
from independent import FLAGS, command, physics
from joules import measure
from measure import metrics
from pairs import onset, paired, summarize
from policy import calibration
from run_memory import execute, sources
from simulate import OUTPUT

# Resolve only after frozen has checked and activated the pinned parent inputs.
prior = importlib.import_module("evidence")
require(Path(prior.__file__).resolve() == PARENT.parent / "evidence.py", "wrong parent evidence")
describe, full_compare, load = prior.describe, prior.full_compare, prior.load


def load_memory(folder, key, t, rec, src, tuning, reference=PARENT):
    raw = (folder / (key + ".npz")).read_bytes()
    parent = PARENT_RAW.get(key)
    require(
        set(rec) == {"task", "parent", "sha256", "size"}
        and rec["size"] == len(raw)
        and b.sha(raw) == rec["sha256"],
        "source hash",
    )
    full_compare(rec["task"], t.fields(), "coordinates")
    require(rec["parent"] == (parent["sha256"] if parent else None), "parent hash")
    group = {}
    if parent:
        if (reference / (key + ".npz")).exists():
            prior = load(reference, key, t, parent)
            group = {p: prior[p] for p in ("dual", "edge")}
        else:
            # The portable kit includes the actual #139 input scripts but no large record files.
            group = {p: execute(src, t, tuning, p) for p in ("dual", "edge")}
    names = ["off"] if parent else ORDER
    columns = (*OUTPUT, *FLAGS)
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        expected = [p + "__" + k for p in names for k in columns]
        require(data.files == expected, "channel list")
        for p in names:
            group[p] = {k: data[p + "__" + k] for k in columns}
    return group


def evaluate(key, t, group, tune):
    diagnostics = {}
    scores = {}
    for p in ORDER:
        z = group[p]
        residual = physics(t, z)
        residual.update(command(t, z, "edge" if p == "off" else p, 0.0 if p == "off" else tune))
        for tag, number in residual.items():
            diagnostics[tag] = max(diagnostics.get(tag, 0.0), number)
        summary = describe(t, z, metrics(t, z))
        if key in PARENT_RAW and p != "off":
            full_compare(summary, PARENT_REVIEW[key][p], "#139 " + key + "/" + p)
        scores[p] = dict(**summary, energy=measure(t, z))
    timing = onset(t, group)
    for tag in ("tail_q_a", "delivery", "release_a"):
        require(scores["dual"][tag] == scores["off"][tag], "different delivery")
    full_compare(
        scores["dual"]["energy"]["pulse"], scores["off"]["energy"]["pulse"], "pulse energy"
    )
    return dict(scores=scores, events=timing, deltas=paired(scores)), diagnostics


def audit(folder, cases=None, reference=PARENT):
    kind = "registered" if cases is None else "local"
    if cases is None:
        cases = grid()
    else:
        require(set(cases) == {"user"}, "local inventory")
    raw = (folder / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    require(
        manifest["contract"] == FROZEN
        and manifest["schema"] == "oeal.t3.hu-memory.archive.v1"
        and manifest["level"] == "model_simulated"
        and manifest["scope"] == kind,
        "wrong scope",
    )
    require(manifest["sources"] == sources(), "different producer")
    require(set(manifest["records"]) == set(cases), "missing case")
    valid = {k + ".npz" for k in cases} | {"manifest.json", "review.json"}
    require(all(p.is_file() and p.name in valid for p in folder.iterdir()), "unexpected file")
    src = b.sources()
    tune = {}
    checks = []
    for hz in sorted({t.hz for t in cases.values()}):
        tune[hz], params = calibration(src, hz)
        checks.append(dict(hz=hz, **params))
    full_compare(checks, manifest["calibration"], "calibration")
    records = {}
    errors = {}
    for n, (key, t) in enumerate(cases.items(), start=1):
        try:
            group = load_memory(
                folder, key, t, manifest["records"][key], src, tune[t.hz], reference
            )
            records[key], diagnostics = evaluate(key, t, group, tune[t.hz][1])
            for name, v in diagnostics.items():
                errors[name] = max(errors.get(name, 0.0), v)
        except (ValueError, KeyError, TypeError) as e:
            raise ValueError(f"{key}: {e}") from e
        if n % 50 == 0:
            print(n, "triples independently audited", flush=True)
    splits, success = summarize(records, cases)
    report = dict(
        schema="oeal.t3.hu-memory.review.v1",
        manifest=b.sha(raw),
        scope=kind,
        contract=FROZEN,
        ticks=len(ORDER) * sum(t.ticks for t in cases.values()),
        errors=errors,
        splits=splits,
        acceptance=success,
        results=records,
    )
    return json.loads(json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--save", action="store_true")
    a = p.parse_args()
    result = audit(a.folder)
    dest = a.folder / "review.json"
    if a.save:
        b.dump(dest, result)
    else:
        full_compare(result, json.loads(dest.read_bytes()))
    print(result["ticks"], "ticks", result["acceptance"])
