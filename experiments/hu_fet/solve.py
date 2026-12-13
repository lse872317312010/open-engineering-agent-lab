"""Run unscored SPICE decks and select the first *complete* common numerical setting."""

import argparse
import io
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from acquisition import (
    PLAN,
    ROOT,
    acquire,
    check,
    dialect,
    executable,
    execute,
    probe,
    probe_check,
    sha,
    write_json,
)
from fixture import LADDER, STEPS, anchors, cases, netlist

VERSION = "oeal.hu.fet.capture.v1"
FILES = [
    "contract.json",
    "dialect.json",
    "conditioning.json",
    "fixture.py",
    "acquisition.py",
    "solve.py",
    "evidence/rejected.json",
    "evidence/preflight.json",
    "evidence/probes.json",
    "../hu_junction/heat.py",
    "../hu_junction/contract.json",
    "../hu_junction/spice.py",
]


def sources():
    return {file: sha((ROOT / file).read_bytes()) for file in FILES}


def grid(rung):
    for c in cases():
        for ps in STEPS:
            yield f"{c['key']}_{ps}ps", netlist(c, ps, rung)


def expected(key):
    if key.endswith("ps"):
        return 6, 400e-9
    if key.startswith("qg_"):
        return 4, 3e-6
    if key.startswith("qoss_"):
        return 5, 1020e-9
    return None, None


def complete(key, data):
    cols, stop = expected(key)
    if data is None or data.ndim != 2 or not data.size or not np.isfinite(data).all():
        return False
    if cols is None:
        return True
    return bool(
        data.shape[1] == cols
        and data[0, 0] == 0
        and abs(data[-1, 0] - stop) < 1e-19
        and np.all(np.diff(data[:, 0]) > 0)
    )


def save_one(out, engine, model, item):
    key, deck = item
    with tempfile.TemporaryDirectory() as tmp:
        code, log, raw = execute(engine, Path(tmp), deck, model)
    result = probe_check(code, log.decode("utf-8", "replace"), bool(raw))
    record = dict(key=key, deck_sha256=sha(deck.encode("ascii")), **result)
    a = None
    if raw:
        record["wrdata_sha256"] = sha(raw)
        try:
            a = np.loadtxt(io.BytesIO(raw), dtype="<f8", ndmin=2)
        except ValueError:
            record["flags"].append("malformed")
        if a is not None and a.size and np.isfinite(a).all():
            record.update(rows=len(a), cols=a.shape[1], last_scale=float(a[-1, 0]))
    record["complete"] = complete(key, a)
    if not record["complete"]:
        record["accepted"] = False
    if a is not None and a.size:
        # Preserve unrounded numeric ngspice wrdata rows in their ORIGINAL SI units and signs.
        record["f64le_sha256"] = sha(a.tobytes())
        file = out / (key + ".npz")
        with file.open("xb") as f:
            np.savez_compressed(f, samples=a)
        record["archive_sha256"] = sha(file.read_bytes())
    return record


def solve(out, binary, local, jobs):
    check(1 <= jobs <= 8, "jobs 1..8")
    out.mkdir(parents=True)
    engine = executable(binary)
    raw = acquire(local)
    p = probe(raw, engine)
    write_json(out / "backend.json", p)
    check(p["passed"] and p["selected"] == "ps_equals/direct", "backend refusal, see backend.json")
    model = dialect(raw, "ps_equals")
    check(sha(model) == p["attempts"][-1]["derived_sha256"], "wrong model")
    header = dict(
        schema=VERSION,
        recorded=sources(),
        engine=PLAN["dialect"]["engine_sha256"],
        backend_sha256=sha((out / "backend.json").read_bytes()),
        model_sha256=sha(model),
    )
    groups = {}
    with ThreadPoolExecutor(jobs) as pool:
        for rung in range(-1, len(LADDER)):
            name = "anchors" if rung < 0 else f"r{rung}"
            folder = out / name
            folder.mkdir()
            batch = anchors() if rung < 0 else grid(rung)
            entries = list(
                pool.map(lambda item, place=folder: save_one(place, engine, model, item), batch)
            )
            rejected = [r["key"] for r in entries if not r["accepted"]]
            print(name, len(entries), "refused", len(rejected), rejected[:8], flush=True)
            groups[name] = dict(entries=entries, refused=rejected)
            write_json(out / f"{name}.json", groups[name])
            if rung < 0:
                check(not rejected, "one or more landmarks failed to converge")
            elif not rejected:
                break
    check(not rejected, "no complete common setting, do not score")
    header.update(selected=rung, groups={n: sha((out / f"{n}.json").read_bytes()) for n in groups})
    write_json(out / "capture.json", header)
    return header


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--ngspice", type=Path, required=True)
    cli.add_argument("--model", type=Path, help="original local TI archive, otherwise fetch it")
    cli.add_argument("--jobs", type=int, default=2)
    args = cli.parse_args()
    solve(args.out, args.ngspice, args.model, args.jobs)
