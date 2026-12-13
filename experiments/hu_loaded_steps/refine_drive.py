"""Run the two natural profiles, then change only aperture and optional rail sources."""

import argparse
import math
import platform
import tempfile
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from unittest.mock import patch

import numpy as np
import scipy
from plan import BY_KEY, FREEZE, HERE, RAW, REG, all_trials, check, pin, read

# isort: split
import drive
import generate
import replay_io
from common import write
from design import CFG, TICKS, extract, sha
from feedback import Feedback
from protocol import bind_sources


def aperture(z, setup):
    half = z["edge_half"]
    last = np.r_[np.flatnonzero(np.diff(half)), len(half) - 1]
    check(np.array_equal(half[last], np.arange(2 * TICKS)), "donor half clock")
    mid = last[::2]
    check(
        np.max(abs(z["edge_end_s"][mid] - (np.arange(TICKS) + 0.5) * CFG["period_s"])) < 2e-14,
        "donor time",
    )
    # The last capture is unused. Keep it so the final call sees a real aperture as well.
    return dict(
        probe_ia=np.r_[0.0, z["edge_ia_a"][mid]],
        probe_ib=np.r_[0.0, z["edge_ib_a"][mid]],
        probe_bus=np.r_[CFG["bus_v"], z["edge_vdc_v"][mid]],
        nominal_theta=np.r_[math.radians(setup["angle_deg"]), z["edge_theta_rad"][mid]],
    )


class Receiver(Feedback):
    def capture_half(self, k, state, bus, first):
        # Keep the receiver's ordinary ADC, speed buffer, estimator and controller.
        replay_io.capture(super(), k, state, bus, first)


class RailSource:
    def __init__(self, normal, masks):
        self.normal = normal
        self.rows = (masks[:, None] & [4, 2, 1] != 0).astype(int)
        self.used = 0

    def __call__(self, cmd, blank, current, bus, settings):
        ordinary = self.normal(cmd, blank, current, bus, settings)
        check(bus == 1 and self.used < 2 * len(self.rows), "rail clock")
        actual = self.rows[self.used // 2]
        self.used += 1
        check(
            all(b or i == j for b, i, j in zip(blank, actual, ordinary, strict=True)),
            "nonblanked override",
        )
        return actual


def metadata():
    return dict(
        schema="oeal.t3.hu-loaded-steps.raw.v1",
        registration=FREEZE,
        contract=REG,
        producer={name: sha(HERE / name) for name in ("plan.py", "refine_drive.py")},
        python=platform.python_version(),
        numpy=np.__version__,
        scipy=scipy.__version__,
    )


def descriptor(t, name, digest, inherited=False):
    return dict(
        trace=name,
        sha256=digest,
        origin="#142" if inherited else "local",
        donor=t.donor.key if t.donor else None,
        role=t.role,
        n=t.cell.n,
    )


def path_for(row, folder):
    path = (RAW if row["origin"] == "#142" else folder) / row["trace"]
    pin(path, row["sha256"])
    return path


def execute(t, *, sources, folder, inherit, donors=None):
    if inherit and t.inherited:
        base = BY_KEY[t.key]
        row = descriptor(t, base["trace"], base["sha256"], True)
        path_for(row, folder)
        return t.key, row
    if t.donor is None:
        name, digest = generate.simulate(t.cell, sources=sources, folder=folder)
        return t.key, descriptor(t, name, digest)
    source = path_for(donors[t.donor.key], folder)
    out = folder / (t.key + ".json")
    if source.suffix != ".npz":
        write(out, dict(unavailable=t.donor.key, donor_sha256=sha(source)))
        return t.key, descriptor(t, out.name, sha(out))

    drive.prepare(sources)
    import p7_bridge
    from p9_target_loop import DomainStop

    setup = t.cell.point.setup
    feedback = Receiver(t.cell.point.fixture, "pulse", t.cell.profile, setup=setup)
    with np.load(source, allow_pickle=False) as z:
        donor = aperture(z, setup)
        rails = RailSource(p7_bridge.pole_voltages, z["edge_rails"]) if t.role == "R" else None
    with ExitStack() as stack:
        stack.enter_context(patch.object(replay_io, "_donor", donor))
        if rails:
            stack.enter_context(patch.object(p7_bridge, "pole_voltages", rails))
        try:
            name, digest = drive.simulate(
                t.cell.case,
                sources=sources,
                table_path=sources / "plant.json",
                output=folder,
                feedback=feedback,
                trace_name=t.key + ".npz",
            )
        except DomainStop as stop:
            write(out, stop.detail)
            return t.key, descriptor(t, out.name, sha(out))
        if rails:
            check(rails.used == 2 * len(rails.rows), "unused rail history")
    return t.key, descriptor(t, name, digest)


def run(output, jobs=1, local=None, inherit=False):
    check(not output.exists(), "choose a fresh output")
    check(not (local is not None and inherit), "local inputs must start cold")
    sequence = all_trials(local)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        root = Path(tmp)
        sources = root / "sources"
        extract(sources)
        folder = root / "result"
        folder.mkdir()
        schedule = partial(execute, sources=sources, folder=folder, inherit=inherit)
        files = {}
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=bind_sources, initargs=(sources,)
        ) as pool:
            for replay in (False, True):
                batch = [t for t in sequence if (t.donor is not None) == replay]
                fn = partial(schedule, donors=files.copy()) if replay else schedule
                for key, row in pool.map(fn, batch):
                    check(key not in files, "duplicate trial")
                    files[key] = row
                    print(len(files), row["origin"], row["trace"], row["sha256"], flush=True)
        write(
            folder / "manifest.json", dict(**metadata(), local=local, inherit=inherit, files=files)
        )
        folder.rename(output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument(
        "--inherit", action="store_true", help="Use 60 verified parent traces in a full checkout"
    )
    mode.add_argument("--input", type=Path, help="One local input instead of the registered matrix")
    args = cli.parse_args()
    run(args.output.resolve(), args.jobs, read(args.input) if args.input else None, args.inherit)
