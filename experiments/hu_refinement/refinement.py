"""Time resolution and ranking rules only. The original electromechanical solver is reused."""

import hashlib
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
FILE = ROOT / ("refinement.json" if (ROOT / "refinement.json").exists() else "contract.json")
PLAN = json.loads(FILE.read_bytes())
M = PLAN["matrix"]
PRIMARY = "worst_rms_rad_s"
GRIDS = (1, 2, 4, 8)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def axes(settings):
    registered = [(s, M["angle_mdeg"], 1) for s in M["forward_seeds"]] + [
        (M["reverse_sentinel"], M["angle_mdeg"], -1)
    ]
    if not settings:
        return registered
    if set(settings) == {"block"}:
        i = settings["block"]
        require(type(i) is int and 0 <= i < len(registered), "block index")
        return [registered[i]]
    require(set(settings) == {"seed", "angle", "direction"}, "partial settings")
    seed, angle, direction = settings["seed"], settings["angle"], settings["direction"]
    require(type(seed) is int and 0 <= seed < 2**32, "uint32 seed")
    require(type(direction) is int and direction in (-1, 1), "direction")
    require(
        type(angle) in (int, float)
        and math.isfinite(angle)
        and 0 <= angle < 360
        and round(angle, 3) == angle,
        "millidegrees [0,360)",
    )
    return [(seed, round(angle * 1000), direction)]


def clock_grid(n):
    require(type(n) is int and n in GRIDS, "subdivision count")
    return math.lcm(4096, 100, 20) * max(GRIDS)


def subdivisions(end, n, halves=81720):
    scale = clock_grid(n)
    unit = 25e-6 / scale
    require(
        end.ndim == 1 and end.size > 0 and end.size % n == 0 and np.isfinite(end).all(),
        "edge count",
    )
    t = np.rint(end / unit).astype("<i8")
    require(np.max(np.abs(end - t * unit)) <= 2e-15, "off-lattice endpoint")
    require(t[-1] == halves * scale, "duration")
    dt = np.diff(t, prepend=0).reshape(-1, n)
    require(np.all(dt[:, 0] > 0) and np.all(dt == dt[:, 0, None]), "unequal dwell split")
    boundaries = t[n - 1 :: n]
    ids = np.searchsorted(boundaries, np.arange(1, halves + 1, dtype=np.int64) * scale)
    require(np.all(boundaries[ids] == np.arange(1, halves + 1) * scale), "missing half")
    # Before splitting, every boundary is on the common 4096/100 lattice.
    require(np.all(boundaries % max(GRIDS) == 0), "non-carrier dwell")
    return dict(
        units_per_half=scale,
        dwell_count=len(boundaries),
        first_width=int(dt[0, 0]),
        min_width=int(dt[:, 0].min()),
        max_width=int(dt[:, 0].max()),
        end_units_sha256=hashlib.sha256(t.tobytes()).hexdigest(),
    )


def classify(pi, hu):
    limit = abs(pi[1] - pi[0]) + abs(hu[1] - hu[0]) + 1e-10
    diff = [b - a for a, b in zip(pi, hu, strict=True)]
    if min(diff) > limit:
        return "higher"
    return "lower" if max(diff) < -limit else "uncertain"


def persist(screens, eligible):
    require(len(screens) == 3, "three adjacent comparisons")
    if not eligible:
        return "ineligible"
    return (
        screens[-1]
        if screens[1] == screens[-1] and screens[-1] in ("lower", "higher")
        else "uncertain"
    )


def first_change(x, y, keys):
    change = np.logical_or.reduce([x[k] != y[k] for k in keys])
    indices = np.flatnonzero(change)
    return (int(indices[0]) if len(indices) else None, len(indices))


def reconstruct(r, z):
    """Recover the complete integration and ADC index lattices from saved duty words."""
    n = r["n"]
    scale = clock_grid(n)
    half = np.arange(2 * 40860, dtype=np.int64)
    rise = half % 2 == 0
    start = half * scale
    stop = len(half) * scale
    cuts = [start + scale]
    for col, p in enumerate("abc"):
        counts = np.empty(len(half), dtype=np.int64)
        counts[0] = r["initial_word"][col]
        counts[2::2] = z["u2" + p][:-1]
        counts[1::2] = z["latch_" + p]
        require(np.all((counts >= 0) & (counts <= 4096)), "counter range")
        # Every reversal starts a blank. A subsequent reversal cancels it.
        pre = np.where(rise, counts == 4096, counts > 0)
        post = np.where(rise, counts > 0, counts == 4096)
        transitions = start[1:][pre[1:] != post[:-1]]
        edge = start + np.where(rise, 4096 - counts, counts) * (scale // 4096)
        changes = np.sort(np.r_[transitions, edge[(counts > 0) & (counts < 4096)]])
        if len(changes):
            blank_end = np.minimum(changes + scale * 3 // 100, np.r_[changes[1:], stop])
            cuts.extend((changes, blank_end))
    t = np.unique(np.concatenate(cuts))
    dt = np.diff(t, prepend=0)
    require(t[-1] == stop and np.all(dt % n == 0), "dwell divisibility")
    widths = dt // n
    end = np.cumsum(np.repeat(widths, n), dtype="<i8")
    digest = hashlib.sha256(end.tobytes()).hexdigest()
    proof = dict(
        units_per_half=scale,
        dwell_count=len(t),
        first_width=int(widths[0]),
        min_width=int(widths.min()),
        max_width=int(widths.max()),
        end_units_sha256=digest,
    )
    require(r["lattice"] == proof and len(end) == r["edge_count"], "PWM-derived grid")
    for k, v in r["arrays"].items():
        if k.startswith("edge_"):
            require(v[1] == len(end), "edge count " + k)
    target = z["adc_time_ns"][1:].astype(np.int64) * scale
    require(np.all(target % 25000 == 0), "off-lattice ADC")
    target //= 25000
    where = np.searchsorted(end, target)
    h = hashlib.sha256(np.r_[-1, where].astype("<i4").tobytes()).hexdigest()
    require(r["arrays"]["probe_edge"] == ["<i4", 40860, h], "probe bracket")
    require(np.count_nonzero(end[where] != target) == r["probe"]["partial_count"], "partial count")
