"""Frozen axes and independent input and decision checks for the margin experiment."""

import hashlib
import json
import math
from functools import lru_cache
from itertools import product
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
FILE = ROOT / ("margin.json" if (ROOT / "margin.json").exists() else "contract.json")
PLAN = json.loads(FILE.read_bytes())
M = PLAN["matrix"]
PRIMARY = "worst_rms_rad_s"


def axes(settings):
    signs = M["directions"]
    if not settings:
        return list(product(M["seeds"], M["angles_mdeg"], signs))
    seed = settings.get("seed")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("expected uint32 seed")
    if set(settings) == {"seed"} and seed in M["seeds"]:
        return list(product([seed], M["angles_mdeg"], signs))
    if set(settings) != {"seed", "angle", "direction"}:
        raise ValueError("custom block requires seed, mechanical angle and direction")
    angle, d = settings["angle"], settings["direction"]
    if (
        type(angle) not in (float, int)
        or not math.isfinite(angle)
        or not 0 <= angle < 360
        or round(angle, 3) != angle
    ):
        raise ValueError("expected mechanical angle [0,360) at millidegree resolution")
    if type(d) is not int or d not in signs:
        raise ValueError("expected direction -1 or +1")
    return [(seed, round(angle * 1000), d)]


@lru_cache(maxsize=8)
def noise(seed):
    rng = np.random.Generator(np.random.PCG64(seed))
    data = rng.integers(-1, 2, size=(40860, 4)).astype("<i4")
    data[0] = 0
    return {
        "noise_" + key: ["<i4", len(col), hashlib.sha256(col.tobytes()).hexdigest()]
        for key, col in zip(("a", "b", "bus", "encoder"), data.T, strict=True)
    }


def verify_inputs(seed, arrays):
    for name, spec in noise(seed).items():
        if arrays.get(name) != spec:
            raise ValueError(f"mismatched {name} for seed {seed}")


def decision(pi, hu, eligible):
    if not eligible:
        return "ineligible"
    spread = abs(pi[1] - pi[0]) + abs(hu[1] - hu[0]) + 1e-10
    diffs = [h - p for p, h in zip(pi, hu, strict=True)]
    if max(diffs) < -spread:
        return "lower"
    return "higher" if min(diffs) > spread else "uncertain"


def claims(pairs):
    by = {(p["seed"], p["initial_mdeg"], p["direction"]): p["verdict"] for p in pairs}
    if len(by) != len(pairs) or set(by) != set(axes({})):
        raise ValueError("incomplete or duplicated registered grid")

    def passes(d, angles):
        return all(by[s, a, d] == "lower" for s, a in product(M["seeds"], angles))

    return {
        name: dict(center=passes(d, [M["anchor_mdeg"]]), neighbourhood=passes(d, M["angles_mdeg"]))
        for name, d in (("forward", 1), ("reverse", -1))
    }
