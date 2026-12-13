"""Persist four complete, independent schedules per excitation. No adaptive tuning."""

import argparse
import platform
from pathlib import Path

import numpy as np
import scipy
from basis import HASH, HERE, POLICIES, b, grid, require
from policy import Schedule, calibration, local_limit


def produce(directory, cases=None):
    kind = "registered" if cases is None else "local"
    if cases is None:
        cases = grid()
    directory.mkdir(parents=True, exist_ok=False)
    src = b.sources()
    rates = sorted({t.hz for t in cases.values()})
    tuning = {}
    params = []
    for hz in rates:
        tuning[hz], evidence = calibration(src, hz)
        params.append(dict(hz=hz, **evidence))
    reductions = {}
    rows = {}
    for n, (key, t) in enumerate(cases.items(), start=1):
        spec = tuning[t.hz]
        if (t.hz, t.scale) not in reductions:
            reductions[(t.hz, t.scale)] = local_limit(src, t, spec)
        archive = {}
        for policy in POLICIES:
            table = Schedule(src, t, policy, spec).run()
            require(len(table) == 41, "raw channels")
            archive.update({policy + "__" + name: v for name, v in table.items()})
        path = directory / (key + ".npz")
        with path.open("xb") as f:
            np.savez_compressed(f, **archive)
        rows[key] = dict(task=t.fields(), size=path.stat().st_size, sha256=b.sha(path.read_bytes()))
        if n % 50 == 0:
            print(n, "paired inputs", flush=True)
    sources = {
        p: b.sha((HERE / p).read_bytes()) for p in ("policy.py", "run_release.py", "basis.py")
    }
    b.dump(
        directory / "manifest.json",
        dict(
            schema="oeal.t3.hu-release.archive.v1",
            level="model_simulated",
            scope=kind,
            contract=HASH,
            sources=sources,
            runtime=dict(
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__
            ),
            calibration=params,
            reductions=list(reductions.values()),
            records=rows,
        ),
    )
    print(len(rows), "inputs", len(POLICIES) * len(rows), "trajectories")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    produce(parser.parse_args().output)
