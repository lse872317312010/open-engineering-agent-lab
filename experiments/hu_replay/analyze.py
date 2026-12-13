"""Audit all controls again from the saved files and reconstruct the full comparison."""

from collections import Counter

import numpy as np
from isolates import (
    SENSORS,
    N,
    analog_codes,
    assert_pinned,
    diagnostics,
    discrepancy,
    interventions,
    rails_expected,
    require,
    sha,
    split,
    threshold,
)
from margin_protocol import decision
from margin_review import inputs as check_input
from matrix import NATIVE, OLD, PLAN, REF, Replay, load_npz
from refinement import reconstruct
from review_angle import compare, record

PRIMARY = PLAN["primary"]
METRICS = PLAN["metrics"]
CORNERS = ("A", "R", "B", "C", "D")


def signature(a):
    return [a.dtype.str, len(a), sha(a.tobytes())]


def integer_gates(r, z, end):
    """Rebuild high-side commands at dwell starts, independently of the solver loop."""
    n = r["n"]
    scale = 819200
    stops = end[n - 1 :: n].copy()
    start = np.r_[0, stops[:-1]]
    half, offset = np.divmod(start, scale)
    rising = half % 2 == 0
    cmd = np.zeros(len(half), dtype="u1")
    blank = np.zeros_like(cmd)
    for phase, p in enumerate("abc"):
        duty = np.empty(2 * N, dtype="<i8")
        duty[0] = r["initial_word"][phase]
        duty[2::2] = z["u2" + p][:-1]
        duty[1::2] = z["latch_" + p]
        width = duty[half] * 200
        on = np.where(rising, offset >= scale - width, offset < width)
        last = np.maximum.accumulate(np.where(np.r_[False, on[1:] != on[:-1]], start, -scale))
        cmd = cmd * 2 + on
        blank = blank * 2 + (start - last < 24576)
    for k, v in (("edge_cmd", cmd), ("edge_blank", blank), ("edge_half", half)):
        require(signature(np.repeat(v.astype("<i4"), n)) == r["arrays"][k], "gate hash " + k)
    return stops, cmd.repeat(n), blank.repeat(n)


def reference(r, base, portable):
    # Apply the unchanged parent limits to explicit cross-host comparisons only.
    if not portable:
        require(r == base, "closed source drift " + r["key"])
    else:
        shared = {
            k: REF[k]
            for k in ("contract_sha256", "clock_sha256", "model_sha256", "settings", "paper")
        }
        shared["comparisons"] = []
        compare(dict(shared, cases=[r]), dict(shared, cases=[base]), True)
    return sorted(k for k, v in base["arrays"].items() if r["arrays"][k] != v)


def check_aux(c, r, aux, z, meta, end):
    fields = {"nominal_theta", "encoder", "rails"}
    lock = isinstance(c, Replay) and c.lock
    require(set(aux) == fields | ({"natural_rails"} if lock else set()), "auxiliary signals")
    require(
        aux["nominal_theta"].shape == (N,)
        and aux["nominal_theta"].dtype == "<f8"
        and np.isfinite(aux["nominal_theta"]).all(),
        "encoder observation",
    )
    require(signature(aux["encoder"]) == r["arrays"]["encoder"], "controller encoder digest")
    require(
        abs(aux["nominal_theta"][0] - np.deg2rad(c.initial_mdeg / 1000)) <= 1e-14, "initial angle"
    )
    rails = aux["rails"]
    require(
        rails.dtype == "u1"
        and rails.shape == end.shape
        and rails.max() <= 7
        and signature(rails.astype("<i4")) == r["arrays"]["edge_rails"],
        "physical rails",
    )
    stops, cmd, blank = integer_gates(r, z, end)
    require(not np.any((rails ^ cmd) & (7 ^ blank)), "unblanked mismatch")
    if lock:
        a = aux["natural_rails"]
        require(a.dtype == "u1" and a.shape == rails.shape and a.max() <= 7, "sign history")
        require(np.array_equal(rails_expected(rails[::2], a, blank), rails), "lock")
        require(meta["overridden"] == discrepancy(a, rails, end), "prescribed event count")
    else:
        require(meta["overridden"] is None, "false rail replay")
    return stops


def verify(folder, cell, entry, source, noise, portable):
    r, meta = entry["row"], entry["aux"]
    require(
        set(entry) == {"row", "aux"} and set(meta) == {"file", "size", "sha256", "overridden"},
        "entry",
    )
    require(
        r["key"] == cell.key
        and r["trace"] == cell.key + ".npz"
        and meta["file"] == cell.key + ".aux.npz",
        "file identity",
    )
    z = load_npz(folder / r["trace"], r["sha256"])
    aux = load_npz(folder / meta["file"], meta["sha256"])
    require((folder / meta["file"]).stat().st_size == meta["size"], "auxiliary size")
    check_input(cell, r)
    record(cell, r, z, portable)
    end = reconstruct(r, z)
    stops = check_aux(cell, r, aux, z, meta, end)
    z.update(aux)
    z["stops"] = stops
    codes = analog_codes(z, noise)
    drift = None
    if isinstance(cell, Replay):
        require(source is not None and source["row"]["key"] == cell.source_key, "unbound replay")
        require(source["row"]["initial_word"] == r["initial_word"], "origin word")
        donor = source["z"]
        assert_pinned(donor, z)
        require(np.array_equal(donor["stops"], stops), "PWM schedule changed")
        if cell.lock:
            require(np.array_equal(donor["rails"].repeat(2), z["rails"]), "source rails mismatch")
    else:
        require(source is None, "false donor")
        if cell.key in OLD:
            drift = reference(r, OLD[cell.key], portable)
        for k in SENSORS:
            require(np.array_equal(codes[k], z[k]), "sensor reconstruction " + k)
    z["actual_codes"] = codes
    return dict(z=z, row=r, drift=drift, metadata=meta)


def prefix(x, y, half):
    # The first differing applied half can split a controller tick.
    k = N if half is None else half // 2
    for name in ("id", "iq", "bus", "torque", "speed", "theta", "phase", "winding", "junction_c"):
        require(np.array_equal(x[name][:k], y[name][:k]), "physical prefix " + name)
    return k


def rail_delta(coarse, fine, m):
    require(np.array_equal(coarse["stops"], fine["stops"]), "different switch dwell boundaries")
    dt = np.diff(fine["stops"], prepend=0)
    require(np.all(dt % m == 0), "common rail lattice")
    end = np.cumsum(np.repeat(dt // m, m))
    return discrepancy(coarse["rails"].repeat(2), fine["rails"], end)


def waveform(x, y):
    diff = y["speed"] - x["speed"]
    return dict(
        max_speed_rad_s=float(np.abs(diff).max()),
        max_tick=int(np.abs(diff).argmax()),
        rms_speed_rad_s=float(np.sqrt(np.mean(diff**2))),
        peak_bus_v=float(np.max(np.abs(y["bus"] - x["bus"]))),
        peak_dq_a=float(np.max(np.hypot(y["id"] - x["id"], y["iq"] - x["iq"]))),
    )


def contrast(group, noise):
    a, r, b, c, d = [v["z"] for v in group]
    event = diagnostics(a, d)
    event["thresholds"] = threshold(a, d, noise, event)
    half = event["first_applied_half"]
    event["matched_ticks"] = prefix(b, d, half)
    prefix(c, a, half)
    # Before the first different input the independently integrated physical feedback
    # must also have the same codes as the closed path at each destination resolution.
    stop = event["first_input"]
    upto = N if stop is None else stop + 1
    for left, right in ((b, d), (c, a)):
        for k in SENSORS:
            require(
                np.array_equal(left["actual_codes"][k][:upto], right[k][:upto]),
                "sensor prefix " + k,
            )
    m = group[-1]["row"]["n"]
    return dict(
        cases={k: v["row"]["key"] for k, v in zip(CORNERS, group, strict=True)},
        events=event,
        replay_pass=all(v["row"]["joint_pass"] for v in group[1:4]),
        forward_rails=rail_delta(a, b, m),
        reverse_rails=rail_delta(c, d, m),
        prescribed=group[1]["metadata"]["overridden"],
        waveform={
            k: waveform(x, y)
            for k, x, y in (
                ("total", a, d),
                ("quadrature", a, r),
                ("diode", r, b),
                ("feedback", b, d),
                ("words_first", a, c),
                ("grid_last", c, d),
            )
        },
        metrics={k: split(*(v["row"][k] for v in group)) for k in METRICS},
    )


def compare_pair(matrix, by, n, m, noise):
    arms = {}
    for name in NATIVE:
        group = [by[c.key] for c in matrix[name, n]]
        arms[name] = contrast(group, noise)
    p, h = [[by[key]["row"] for key in arms[name]["cases"].values()] for name in NATIVE]
    eligible = all(r["joint_pass"] for r in (p[0], p[4], h[0], h[4]))
    left, right = ([a[0][PRIMARY], a[4][PRIMARY]] for a in (p, h))
    verdict = decision(left, right, eligible)
    if p[0]["key"] in OLD:
        expected = next(
            s
            for block in REF["blocks"]
            for s in block["screens"]
            if s["baseline"] == [p[0]["key"], p[4]["key"]]
        )
        require(verdict == expected["verdict"], "natural decision drift")
    effects = {}
    for k in METRICS:
        raw = [y[k] - x[k] for x, y in zip(p, h, strict=True)]
        effects[k] = dict(delta=raw, **split(*raw))
        for term in ("total", "quadrature", "diode", "feedback", "words_first", "grid_last"):
            require(
                abs(
                    effects[k][term]
                    - arms["hu_dual"]["metrics"][k][term]
                    + arms["pi"]["metrics"][k][term]
                )
                <= 1e-10,
                "difference closure",
            )
    return dict(grids=[n, m], eligible=eligible, verdict=verdict, arms=arms, metrics=effects)


def analyze(folder, groups, records, portable, pair):
    blocks = []
    findings = {}
    for closed, cross, sides in groups:
        c = closed[0]
        rng = np.random.default_rng(c.seed)
        noise = rng.integers(-1, 2, (N, 4)).astype("<i4")
        noise[0] = 0
        by = {}
        for cell in closed + cross:
            donor = by[cell.source_key] if isinstance(cell, Replay) else None
            item = verify(folder, cell, records[cell.key], donor, noise, portable)
            by[cell.key] = item
            if item["drift"]:
                findings[cell.key] = item["drift"]
        checks = [compare_pair(sides, by, n, m, noise) for n, m in interventions(pair)]
        blocks.append(
            dict(seed=c.seed, direction=c.direction, initial_mdeg=c.initial_mdeg, pairs=checks)
        )
        by.clear()
    categories = {}
    for name, items in (
        ("closed", [v for v in records.values() if "origin" not in v["row"]]),
        ("pwm", [v for v in records.values() if v["row"].get("lock") is False]),
        ("rails", [v for v in records.values() if v["row"].get("lock") is True]),
    ):
        categories[name] = dict(
            total=len(items), joint_passes=sum(int(x["row"]["joint_pass"]) for x in items)
        )
    screens = Counter(s["metrics"][PRIMARY]["screen"] for b in blocks for s in b["pairs"])
    summary = dict(
        counts=categories,
        screen=dict(screens),
        raw_control_drift=findings,
        windows=sum(v["row"]["windows"] for v in records.values()),
        substeps=sum(v["row"]["edge_count"] for v in records.values()),
    )
    return dict(blocks=blocks, summary=summary)
