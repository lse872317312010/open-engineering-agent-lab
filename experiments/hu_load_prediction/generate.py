"""Orchestrate the historical closed-loop engine without editing its controller or plant."""

import argparse
import importlib.util
import platform
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from pathlib import Path

import numpy as np
import scipy
from design import CONTRACT, HERE, REGISTRATION, cells, check, extract, points, read, request, sha

# isort: split
import drive
from common import write
from feedback import Feedback
from protocol import bind_sources

SOURCES = ("design.py", "generate.py")


@lru_cache(maxsize=1)
def with_tracking():
    """Confine the registered configuration override to a private copy of the module."""
    spec = importlib.util.spec_from_file_location("loaded_beta_drive", drive.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class Configured(module.VoltageBias):
        def __init__(self, loop):
            super().__init__(loop)
            self.beta = loop.tracking_beta
            check(0 < self.beta < 1, "expected standard tracking coefficient")
            self.initial = True

        def observe(self, current):
            if self.initial:
                # The parent intentionally disables tracking after creating the estimator.
                check(self.loop.tracking_beta == 0, "parent switch changed")
                self.loop.tracking_beta = self.beta
                self.initial = False
            check(self.loop.tracking_beta == self.beta, "tracking configuration drift")
            return super().observe(current)

    module.VoltageBias = Configured
    return module


def simulate(cell, *, sources, folder):
    drive.prepare(sources)
    from p9_target_loop import DomainStop

    engine = with_tracking() if cell.tracking else drive
    feedback = Feedback(cell.point.fixture, "pulse", cell.profile, setup=cell.point.setup)
    try:
        return engine.simulate(
            cell.case,
            sources=sources,
            table_path=sources / "plant.json",
            output=folder,
            feedback=feedback,
            trace_name=cell.key + ".npz",
        )
    except DomainStop as stop:
        path = folder / (cell.key + ".json")
        write(path, stop.detail)
        return path.name, sha(path)


def metadata():
    return dict(
        schema="oeal.hu.loaded-raw.v1",
        registration=REGISTRATION,
        contract=CONTRACT,
        producer={file: sha(HERE / file) for file in SOURCES},
        python=platform.python_version(),
        numpy=np.__version__,
        scipy=scipy.__version__,
    )


def run(output, jobs=1, local=None):
    check(not output.exists(), "choose a fresh output")
    inputs = [request(local)] if local is not None else points()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        root = Path(tmp)
        sources = root / "sources"
        extract(sources)
        folder = root / "result"
        folder.mkdir()
        fn = partial(simulate, sources=sources, folder=folder)
        files = {}
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=bind_sources, initargs=(sources,)
        ) as pool:
            for filename, digest in pool.map(fn, cells(inputs)):
                files[filename] = digest
                print(len(files), filename, digest, flush=True)
        write(folder / "manifest.json", dict(**metadata(), local=local, files=files))
        folder.rename(output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument(
        "--extract", action="store_true", help="only prepare the field point input kit"
    )
    mode.add_argument(
        "--input", type=Path, help="one local request in place of the registered matrix"
    )
    args = cli.parse_args()
    if args.extract:
        extract(args.output)
    else:
        custom = None
        if args.input:
            custom = read(args.input)
            request(custom)
        run(args.output.resolve(), args.jobs, custom)
