"""Reuse #143 receivers on finer grids and a single reciprocal ADC intervention."""

import argparse
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scope import (
    CONTRACT,
    HERE,
    ORIGINAL,
    REGISTER,
    SINGLE,
    TARGET,
    base,
    check,
    original_path,
    pinned,
    read,
    schedule,
)

# isort: split
import refine_drive
import replay_io
from common import sha, write
from design import extract
from feedback import Feedback
from protocol import bind_sources


class SingleSample(Feedback):
    """Only A is exchanged. Reconstruct the unmeasured third phase as in #134."""

    def capture_half(self, k, state, bus, first):
        if k + 1 == SINGLE["k"]:
            a = float(replay_io.observation("a")[k + 1])
            b = state.field.current_abc_a[1]
            state = replace(
                state, field=replace(state.field, current_abc_a=np.array([a, b, -a - b]))
            )
        super().capture_half(k, state, bus, first)


def metadata():
    current = refine_drive.metadata()
    return dict(
        schema="oeal.hu.wrap-work.raw.v1",
        registration=REGISTER,
        contract=CONTRACT,
        producer={k: sha(HERE / k) for k in ("scope.py", "generate_shaft.py")},
        environment={k: current[k] for k in ("python", "numpy", "scipy")},
        runtime=current["producer"],
    )


def reference(t):
    item = ORIGINAL[t.key]
    return {
        **refine_drive.descriptor(t, item["trace"], item["sha256"]),
        "origin": "#142" if item["origin"] == "#142" else "#143",
    }


def run_one(t, *, sources, folder, donors):
    args = dict(sources=sources, folder=folder, donors=donors, inherit=False)
    if t.role in ("X", "Y"):
        check(
            t.cell.point.key == TARGET and t.cell.arm == SINGLE["arm"],
            "unregistered single-sample trial",
        )
        with patch.object(refine_drive, "Receiver", SingleSample):
            return refine_drive.execute(t, **args)
    return refine_drive.execute(t, **args)


def inherited(seq):
    files = {}
    for t in seq:
        if base(t):
            item = reference(t)
            pinned(original_path(t.key), item["sha256"])
            files[t.key] = item
    return files


def stage(t, item, folder):
    """Provide a temporary donor next to a new run for the pinned #143 API."""
    path = folder / item["trace"]
    check(not path.exists() and base(t), "duplicate staging")
    path.write_bytes(pinned(original_path(t.key), item["sha256"]))
    return path


def generate(output, jobs=1, local=None, inherit=False):
    check(not output.exists(), "choose a fresh output")
    check(not (local is not None and inherit), "local input must start cold")
    tasks = schedule(local)
    files = inherited(tasks) if inherit else {}
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        root = Path(tmp)
        sources = root / "sources"
        extract(sources)
        folder = root / "result"
        folder.mkdir()
        staged = []
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=bind_sources, initargs=(sources,)
        ) as pool:
            for replay in (False, True):
                batch = [t for t in tasks if (t.donor is not None) == replay and t.key not in files]
                donors = {}
                if replay:
                    names = {t.donor.key for t in batch}
                    for t in tasks:
                        if t.key in names:
                            item = files[t.key]
                            if item["origin"] != "local":
                                staged.append(stage(t, item, folder))
                            donors[t.key] = {**item, "origin": "local"}
                # Submit larger receiver grids first within each phase.
                batch.sort(key=lambda t: -t.cell.n)
                fn = partial(run_one, sources=sources, folder=folder, donors=donors)
                for key, row in pool.map(fn, batch):
                    check(key not in files, "duplicate physical path")
                    files[key] = row
                    print(len(files), row["trace"], row["sha256"], flush=True)
        for path in staged:
            path.unlink()
        ordered = {t.key: files[t.key] for t in tasks}
        write(
            folder / "manifest.json",
            dict(**metadata(), local=local, inherit=inherit, files=ordered),
        )
        folder.rename(output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument(
        "--inherit",
        action="store_true",
        help="Read the 120 verified archive records in the repository",
    )
    mode.add_argument(
        "--input", type=Path, help="Override the registered campaign with a local request"
    )
    args = cli.parse_args()
    generate(
        args.output.resolve(), args.jobs, read(args.input) if args.input else None, args.inherit
    )
