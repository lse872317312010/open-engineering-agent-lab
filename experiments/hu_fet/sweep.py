"""Check step dependence by reversing tied DC sweeps and bracketing with fresh OP points."""

import argparse
from pathlib import Path

import numpy as np
import partition
from acquisition import ROOT, acquire, dialect, executable, sha, verified, write_json
from solve import save_one

PLAN_SHA = "84400748059f66afc13428303dd19a137273bc4f67d52c32789290aef807803f"
verified((ROOT / "sweep.json").read_bytes(), PLAN_SHA, "sweep diagnosis")
UV = (500, 50, 5, 0.5)
OP = ("lower", "center", "upper")


def decks(v):
    template = dict(partition.decks(v))["base"]
    for step in UV:
        for name, a, b, sign in (
            ("up", "1.24", "1.26000001", 1),
            ("down", "1.26", "1.23999999", -1),
        ):
            cmd = f"dc vcommon {a} {b} {sign * step}u"
            yield f"{name}_{step}", template.replace("dc vcommon 0 2 .0005", cmd)
    for i, name in enumerate(OP, start=-1):
        yield name, dict(partition.decks(v + i * 1e-6))["reverse"]


def solve(out, direct, engine, model):
    out.mkdir(parents=True)
    verified(
        direct.read_bytes(),
        "6b157f5a0b7a9dd946e7458550a1bb3dcbd308a362434d370286909440ed8fdf",
        "direct threshold",
    )
    with np.load(direct, allow_pickle=False) as npz:
        v = float(npz["samples"][0, 1])
    lib = dialect(acquire(model), "ps_equals")
    rows = [save_one(out, executable(engine), lib, trial) for trial in decks(v)]
    write_json(
        out / "sweep.json",
        dict(entries=rows, plan=PLAN_SHA, adapter=sha(Path(__file__).read_bytes())),
    )
    print([(r["key"], r["accepted"], r.get("rows", 0)) for r in rows])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--direct", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--ngspice", type=Path, required=True)
    cli.add_argument("--model", type=Path)
    a = cli.parse_args()
    solve(a.out, a.direct, a.ngspice, a.model)
