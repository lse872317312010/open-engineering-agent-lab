"""Solve every requested source anew before using its measurement history."""

import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import replay_io
from isolates import require
from margin_worker import one
from matrix import ROOT, Replay, groups, header, inputs, selected
from refine_run import init
from worker import read, v77, write


def solve(task):
    c, source = task
    bench, _, out, _ = v77.worker
    lock = False
    if isinstance(c, Replay):
        require(source["row"]["key"] == c.source_key, "wrong history")
        donor = inputs(out, source)
        lock = c.lock
    else:
        require(source is None, "closed input")
        donor = None
    native = replay_io.install(bench.library, donor, lock)
    finished = False
    try:
        row = one(c)
        aux = replay_io.metadata(out / (c.key + ".aux.npz"))
        finished = True
        return dict(row=row, aux=aux)
    except Exception as err:
        detail = dict(key=c.key, type=type(err).__name__, detail=str(err))
        (out / (c.key + ".failure.json")).write_text(json.dumps(detail, indent=2) + "\n")
        raise
    finally:
        replay_io.clear(native, finished)


def run(req, out):
    settings, pair = req["settings"], req["pair"]
    jobs = req["jobs"]
    ordered = selected(settings, pair)
    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        table = v77.prepare_input(ROOT, Path(tmp))
        lib = v77.compile_step(Path(tmp), 0.002)
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=init, initargs=(ROOT, table, lib, out, req["full"])
        ) as pool:
            for natural, cross, _ in groups(settings, pair):
                for batch in (natural, cross):
                    work = sorted(batch, key=lambda c: -c.n)
                    # The reference hash is checked again when opening the donor.
                    tasks = [
                        (c, rows[c.source_key] if isinstance(c, Replay) else None) for c in work
                    ]
                    for entry in pool.map(solve, tasks):
                        rows[entry["row"]["key"]] = entry
    write(
        out / "report.json", dict(**header(settings, pair), records=[rows[c.key] for c in ordered])
    )


if __name__ == "__main__":
    run(read(ROOT / "request.json"), Path(sys.argv[1]))
