"""Resolve the pinned study before importing any upstream code."""

import hashlib
import importlib
import itertools
import json
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = HERE.parent / "hu_memory"
ARCHIVE = PARENT / "evidence"
HASH = "60667b745ddcf500da5ce40aad2ed6fae0bc8b511102b7b9785fc66526f54ad1"


def pin(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("input changed: " + str(path))
    return data


SPEC = json.loads(pin(HERE / "contract.json", HASH))
for name, digest in SPEC["sources"].items():
    pin(ROOT / name, digest)

sys.path.insert(0, str(PARENT))
old = importlib.import_module("frozen")
require = old.require
require(Path(old.__file__).resolve() == PARENT / "frozen.py", "stale module")
b = old.b
CFG = old.CFG
ARMS = SPEC["arms"]
PICK = SPEC["target"]
REF = SPEC["baseline"]
ONE = SPEC["one_step"]
TOL = ONE["tolerances"]
PAST = json.loads((ARCHIVE / "manifest.json").read_bytes())["records"]
SCORES = json.loads((ARCHIVE / "review.json").read_bytes())["results"]
PRIOR = old.grid()
require(PRIOR.keys() == PAST.keys() == SCORES.keys(), "parent inventory")
require(
    CFG["nominal_inductance_h"] == 8e-4
    and CFG["resistance_ohm"] == 0.3
    and CFG["flux_wb"] == 0.003
    and CFG["period_s"] == 5e-5
    and CFG["bus_v"] == 48,
    "physical derivation",
)


def physical(t):
    return (t.hz, t.scale, t.target_a, t.pulse_ticks, t.recovery_ticks, t.bias, t.age_ns)


def matched():
    groups = {}
    for key, t in PRIOR.items():
        g = groups.setdefault((t.group, *physical(t)), {})
        sensor = "predicted" if t.predicted else "raw"
        require(sensor not in g, "duplicate sensor")
        g[sensor] = key
    out = {}
    for g in groups.values():
        k = g["raw"]
        if not PRIOR[k].age_ns:
            require(len(g) == 1 and PRIOR[k].profile == "now", "duplicate fresh")
            g["predicted"] = k
        require(len(g) == 2, "missing sensor")
        out[k] = g
    require(len(out) == 160 and sum(not PRIOR[k].age_ns for k in out) == 52, "incorrect design")
    return out


PAIRS = matched()
FOCUS = set(old.REGRESSION)
ADVERSE = {
    k for k, s in SCORES.items() if s["scores"]["edge"]["joint"] and not s["scores"]["off"]["joint"]
}
require(ADVERSE == {"reserve-007", "reserve-022"}, "changed counterexamples")


def task_for(t, sensor):
    require(sensor in ("raw", "predicted"), "unknown sensor")
    if t.age_ns == 0:
        return replace(t, predicted=False, profile="now")
    return replace(t, predicted=sensor == "predicted", profile=sensor)


def new_grid(ages):
    blind = SPEC["blind"]
    result = {}
    for s, scales, probes in [
        (blind, blind["scale"], blind["age_ns"]),
        (ONE, [ONE["scale"]], ages),
    ]:
        grid = itertools.product(s["hz"], scales, s["target_a"], probes)
        for j, (hz, scale, target, age) in enumerate(grid):
            key = f"{s['group']}-{j:03d}"
            result[key] = b.Task(
                s["group"],
                hz,
                scale,
                target,
                s["pulse_ticks"],
                s["recovery_ticks"],
                s["bias"],
                "raw",
                age,
                False,
            )
    stimuli = [physical(PRIOR[k]) for k in PAIRS] + [physical(t) for t in result.values()]
    require(len(result) == 168 and len(set(stimuli)) == 328, "overlap")
    return result


def local_task(hz, scale, target_a, pulse_ticks, age_ns):
    t = old.base.short_task(hz, scale, target_a, pulse_ticks, age_ns, "raw" if age_ns else "now")
    return t


def normalize(obj):
    return json.loads(json.dumps(obj, allow_nan=False))


cert = importlib.import_module("certify")
