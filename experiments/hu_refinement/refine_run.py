"""Run the frozen v80 stack on a verified finer carrier lattice."""

import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

from margin_worker import one, selected
from refinement import FILE, GRIDS, PLAN, ROOT, axes
from worker import read, sha, v77, write


def cells(settings):
    result = []
    for s, a, d in axes(settings):
        coarse = list(selected({"angle": a / 1000, "seed": s, "direction": d}))
        result.extend(replace(c, n=n) for c in coarse if c.n == 1 for n in GRIDS)
    return result


def identity(settings):
    return dict(
        schema=PLAN["schema"],
        evidence_level=PLAN["evidence_level"],
        contract_sha256=sha(FILE),
        model_sha256=PLAN["model_sha256"],
        angle_sha256=PLAN["angle_sha256"],
        margin_sha256=PLAN["margin_sha256"],
        paper=PLAN["paper"],
        clock_sha256=None,
        settings=settings,
    )


def init(*args):
    # Bound peak memory for the independent spline audit; each row is independent.
    import audit_design

    original = audit_design.map_values

    def batch(table, theta, dq):
        import numpy as np

        count = len(theta)
        if count < 1500000:
            return original(table, theta, dq)
        answer = np.empty((count, 6))
        for k in range(0, count, 65536):
            part = slice(k, k + 65536)
            answer[part] = original(table, theta[part], dq[part])
        return answer

    audit_design.map_values = batch
    v77.init(*args)


def run(req, out):
    work = cells(req["settings"])
    # Interleave fine and coarse cases; reporting order is independent of scheduling.
    order = [work[i + j] for i in range(0, len(work), 8) for j in (3, 0, 1, 2, 7, 4, 5, 6)]
    with tempfile.TemporaryDirectory() as tmp:
        table = v77.prepare_input(ROOT, Path(tmp))
        lib = v77.compile_step(Path(tmp), 0.002)
        with ProcessPoolExecutor(
            max_workers=req["jobs"], initializer=init, initargs=(ROOT, table, lib, out, req["full"])
        ) as pool:
            rows = {r["key"]: r for r in pool.map(one, order)}
    write(out / "report.json", dict(**identity(req["settings"]), cases=[rows[c.key] for c in work]))


if __name__ == "__main__":
    run(read(ROOT / "request.json"), Path(sys.argv[1]))
