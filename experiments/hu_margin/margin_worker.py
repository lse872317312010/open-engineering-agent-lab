"""Use the unchanged v79 integrator, edge audits and thermal feedback on a new grid."""

import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

from margin_protocol import FILE, PLAN, ROOT, M, axes, verify_inputs
from worker import Angle, cases, check, read, sha, task, v77, write


@dataclass(frozen=True)
class Sample(Angle):
    @property
    def key(self):
        return f"s{self.seed}-" + super().key


def selected(settings):
    for s, a, d in axes(settings):
        args = dict(angle=a / 1000, model=M["profile"], direction=d)
        for base in cases(dict(settings=args, clock_sha256=None)):
            c = replace(Sample(**vars(base)), seed=s)
            check(c.setup["noise_seed"] == s and c.setup["angle_deg"] == a / 1000, "fixture")
            yield c


def one(c):
    r = task(c)
    verify_inputs(c.seed, r["arrays"])
    return r


def identity(settings):
    return dict(
        schema=PLAN["schema"],
        evidence_level=PLAN["evidence_level"],
        contract_sha256=sha(FILE),
        model_sha256=PLAN["kit_sha256"],
        angle_sha256=PLAN["angle_sha256"],
        paper=PLAN["paper"],
        clock_sha256=None,
        settings=settings,
    )


def run(req, out):
    cells = list(selected(req["settings"]))
    with tempfile.TemporaryDirectory() as tmp:
        table = v77.prepare_input(ROOT, Path(tmp))
        lib = v77.compile_step(Path(tmp), 0.002)
        with ProcessPoolExecutor(
            max_workers=req["jobs"],
            initializer=v77.init,
            initargs=(ROOT, table, lib, out, req["full"]),
        ) as pool:
            rows = list(pool.map(one, cells))
    write(out / "report.json", dict(**identity(req["settings"]), cases=rows))


if __name__ == "__main__":
    run(read(ROOT / "request.json"), Path(sys.argv[1]))
