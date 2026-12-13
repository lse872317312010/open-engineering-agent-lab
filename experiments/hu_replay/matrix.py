"""Resource identity and coverage. No mutable discovery of test settings."""

import json
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from isolates import interventions, require, sha
from margin_worker import Sample
from refine_run import cells
from refinement import axes

ROOT = Path(__file__).resolve().parent
FILE = ROOT / "replay-plan.json"
PLAN = json.loads(FILE.read_bytes())
REF = json.loads((ROOT / "reference.json").read_bytes())
OLD = {r["key"]: r for r in REF["cases"]}
NATIVE = ["pi", "hu_dual"]


@dataclass(frozen=True)
class Replay(Sample):
    origin: int
    lock: bool

    @property
    def key(self):
        return super().key + ("-r" if self.lock else "-p") + str(self.origin)

    @property
    def source_key(self):
        return self.key.rsplit("-", 2)[0] + "-" + str(self.origin)


def header(settings, pair):
    require(len(OLD) == 32 and len(REF["blocks"]) == 4, "reference coverage")
    return {
        "schema": PLAN["schema"],
        "evidence_level": PLAN["evidence_level"],
        "parent": PLAN["parent"],
        "contract_sha256": sha(FILE.read_bytes()),
        "reference_sha256": PLAN["parent_review_sha256"],
        "engine_sha256": PLAN["parent_app_sha256"],
        "settings": settings,
        "pair": pair,
    }


def groups(settings, pair):
    adjacent = interventions(pair)
    grid = sorted({n for p in adjacent for n in p})
    params = axes(settings)
    if "angle" not in settings:
        registered = PLAN["matrix"]["blocks"]
        ids = [settings["block"]] if "block" in settings else range(4)
        require(params == [(registered[i][0], 3750, registered[i][1]) for i in ids], "axis drift")
    for s, a, d in params:
        base = cells(dict(angle=a / 1000, seed=s, direction=d))
        closed = [c for c in base if c.n in grid]
        sides = {}
        cross = []
        for inner in NATIVE:
            arm = {c.n: c for c in closed if c.inner == inner}
            for n, m in adjacent:
                left = arm[n]
                right = arm[m]
                r = Replay(**vars(right), origin=n, lock=True)
                b = replace(r, lock=False)
                c = Replay(**vars(left), origin=m, lock=False)
                cross.extend((r, b, c))
                sides[inner, n] = (left, r, b, c, right)
        require(
            len({c.key for c in closed + cross}) == 2 * len(grid) + 6 * len(adjacent),
            "non-unique roles",
        )
        yield closed, cross, sides


def selected(settings, pair):
    return [c for closed, cross, _ in groups(settings, pair) for c in closed + cross]


def load_npz(path, expected, keys=None):
    require(
        path.is_file() and path.stat().st_size < 12000000 and sha(path.read_bytes()) == expected,
        "file fingerprint " + path.name,
    )
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in (keys if keys is not None else z.files)}


def inputs(out, entry):
    row = entry["row"]
    aux = entry["aux"]
    require(
        row["trace"] == row["key"] + ".npz" and aux["file"] == row["key"] + ".aux.npz",
        "trace identity",
    )
    x = load_npz(out / row["trace"], row["sha256"], ("probe_ia", "probe_ib", "probe_bus"))
    x.update(load_npz(out / aux["file"], aux["sha256"], ("nominal_theta", "rails")))
    return x
