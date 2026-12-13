"""Use the #139 command boundary unchanged except for one existing #117 scalar."""

import argparse
import json
import platform
from pathlib import Path

import numpy as np
import scipy
from frozen import FROZEN, HOME, ORDER, PARENT_RAW, b, grid, require
from policy import Schedule, calibration


class Uncorrected(Schedule):
    def loop(self, hz, scale, gain):
        pair = super().loop(hz, scale, gain)
        if self.port is not None:
            require(
                self.policy == "edge" and pair[0] is self.port and not self.port.log,
                "wrong controller lifecycle",
            )
            self.port.inner.tracking_beta = 0.0
        return pair


def execute(src, task, tuning, policy):
    require(policy in ORDER, "unregistered policy")
    if policy == "off":
        return Uncorrected(src, task, "edge", tuning).run()
    return Schedule(src, task, policy, tuning).run()


def sources():
    return {k: b.sha((HOME / k).read_bytes()) for k in ("frozen.py", "run_memory.py")}


def produce(dest, cases=None):
    registered = cases is None
    if registered:
        cases = grid()
    require(bool(cases) and (registered or set(cases) == {"user"}), "scope")
    dest.mkdir(parents=True, exist_ok=False)
    src = b.sources()
    tuning = {}
    params = []
    for hz in sorted({t.hz for t in cases.values()}):
        tuning[hz], cal = calibration(src, hz)
        params.append(dict(hz=hz, **cal))
    rows = {}
    for n, (key, t) in enumerate(cases.items(), start=1):
        external = key in PARENT_RAW
        tables = {}
        for policy in ["off"] if external else ORDER:
            z = execute(src, t, tuning[t.hz], policy)
            require(len(z) == 41, "channels")
            tables.update({policy + "__" + k: v for k, v in z.items()})
        path = dest / (key + ".npz")
        with path.open("xb") as f:
            np.savez_compressed(f, **tables)
        rows[key] = dict(
            task=t.fields(),
            parent=PARENT_RAW[key]["sha256"] if external else None,
            size=path.stat().st_size,
            sha256=b.sha(path.read_bytes()),
        )
        if n % 50 == 0:
            print(n, "inputs saved", flush=True)
    doc = dict(
        schema="oeal.t3.hu-memory.archive.v1",
        contract=FROZEN,
        scope="registered" if registered else "local",
        level="model_simulated",
        sources=sources(),
        runtime=dict(
            python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__
        ),
        calibration=params,
        records=rows,
    )
    b.dump(dest / "manifest.json", json.loads(json.dumps(doc, allow_nan=False)))
    print(
        len(rows),
        "triples with",
        sum(r["parent"] is not None for r in rows.values()),
        "pinned parent records",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    produce(p.parse_args().output)
