"""Produce all delayed observations with the frozen #140 schedule and gain switch."""

import argparse
import json
import platform
from pathlib import Path

import numpy as np
import scipy
from design import ARMS, HASH, HERE, b, new_grid, require, task_for
from policy import calibration
from run_memory import execute
from spectral import numerical


def sources():
    return {
        name: b.sha((HERE / name).read_bytes())
        for name in ("design.py", "spectral.py", "run_factorial.py")
    }


def registered():
    ages = numerical()["ages"]
    require(
        ages == json.loads((HERE / "coefficients.json").read_bytes())["ages"], "probe ages changed"
    )
    return new_grid(ages)


def owners(t):
    return {a: (a if t.age_ns else "raw_" + a.split("_")[1]) for a in ARMS}


def generate(src, t, tuning):
    for arm, owner in owners(t).items():
        if owner == arm:
            sensor, gain = ARMS[arm]
            z = execute(src, task_for(t, sensor), tuning, gain)
            require(len(z) == 41, "missing channels")
            yield arm, z


def produce(folder, request=None):
    cases = registered() if request is None else {"user": request}
    folder.mkdir(parents=True, exist_ok=False)
    src = b.sources()
    tuning = {}
    calibration_rows = []
    for hz in sorted({t.hz for t in cases.values()}):
        tuning[hz], row = calibration(src, hz)
        calibration_rows.append(dict(hz=hz, **row))
    records = {}
    for j, (key, t) in enumerate(cases.items(), 1):
        data = {
            arm + "__" + k: col for arm, z in generate(src, t, tuning[t.hz]) for k, col in z.items()
        }
        path = folder / (key + ".npz")
        with path.open("xb") as f:
            np.savez_compressed(f, **data)
        records[key] = dict(
            task=t.fields(),
            owners=owners(t),
            size=path.stat().st_size,
            sha256=b.sha(path.read_bytes()),
        )
        if j % 32 == 0:
            print(j, "saved", flush=True)
    manifest = dict(
        schema="oeal.t3.hu-prediction.archive.v1",
        contract=HASH,
        level="model_simulated",
        scope="registered" if request is None else "local",
        sources=sources(),
        calibration=calibration_rows,
        runtime=dict(
            python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__
        ),
        records=records,
    )
    b.dump(folder / "manifest.json", manifest)
    print(len(records), "physical inputs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    produce(parser.parse_args().output)
