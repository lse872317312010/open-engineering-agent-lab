"""Reuse the published closed-loop receiver, changing a subset of measured inputs only."""

import argparse
import platform
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import scipy
from study import CASES, CHANNELS, DIRECTIONS, check, cold_sources, header, inputs, sha, stem, write


def receiver(group):
    import replay_io
    from design import TICKS
    from feedback import Feedback

    class Partial(Feedback):
        def capture_half(self, k, state, bus, first):
            if k + 1 < TICKS:
                a, b = state.field.current_abc_a[:2]
                if "a" in CHANNELS[group]:
                    a = float(replay_io.observation("a")[k + 1])
                if "b" in CHANNELS[group]:
                    b = float(replay_io.observation("b")[k + 1])
                view = replace(state.field, current_abc_a=np.array([a, b, -a - b]))
                state = replace(state, field=view)
            super().capture_half(k, state, bus, first)

    return Partial


def execute(n, group, pair, paths, sources, output):
    import refine_drive

    _, donor, all_sensors, _ = DIRECTIONS[n]
    trial = pair[all_sensors]
    src = paths[donor]
    check(trial.cell.n == n and trial.donor.key == pair[donor].key, "wrong direction")
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        folder = Path(tmp)
        shutil.copyfile(src, folder / src.name)
        donors = {trial.donor.key: dict(origin="local", trace=src.name, sha256=sha(src))}
        with patch.object(refine_drive, "Receiver", receiver(group)):
            key, item = refine_drive.execute(
                trial, sources=sources, folder=folder, inherit=False, donors=donors
            )
        raw = folder / item["trace"]
        check(key == trial.key and item["sha256"] == sha(raw), "unexpected output")
        check(raw.suffix in (".npz", ".json"), "unrecognized status")
        dest = output / (stem(n, group) + raw.suffix)
        check(not dest.exists(), "duplicate intervention")
        raw.rename(dest)
    return dict(
        recipient_n=n,
        group=group,
        donor=trial.donor.key,
        donor_sha256=sha(src),
        trace=dest.name,
        sha256=sha(dest),
    )


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        sources, pair = cold_sources(Path(tmp))
        paths = inputs(pair)
        records = {}
        for n, group in CASES:
            name = stem(n, group)
            records[name] = execute(n, group, pair, paths, sources, output)
            print(name, records[name]["trace"], records[name]["sha256"], flush=True)
        versions = dict(
            python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__
        )
        write(output / "manifest.json", dict(**header(), environment=versions, records=records))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    run(cli.parse_args().output.resolve())
