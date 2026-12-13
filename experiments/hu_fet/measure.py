"""Measure external pin signals; fail closed on invalid scales, sign errors or missed edges."""

import numpy as np
from acquisition import PLAN, ROOT, check, verified
from fixture import CHANNELS, STEPS, SW
from scipy.integrate import trapezoid
from scipy.interpolate import make_interp_spline

READOUT = "75ef748e060ffd71b6f2fe0431ec6441131db2cdb2830097ae56151b794e84c4"
verified((ROOT / "readout.json").read_bytes(), READOUT, "readout conventions")
GATES = PLAN["acceptance"]
DEVICE_TIMES = ("td_on_ns", "rise_ns", "td_off_ns", "fall_ns")
ALL_TIMES = (*DEVICE_TIMES, "command_td_on_ns", "command_td_off_ns")


def interval(t, y, lo, hi):
    check(
        t.ndim == y.ndim == 1
        and len(t) == len(y) >= 2
        and np.isfinite(t).all()
        and np.isfinite(y).all()
        and np.all(np.diff(t) > 0)
        and t[0] <= lo < hi <= t[-1],
        "bad or incomplete interval",
    )
    i, j = np.searchsorted(t, lo, side="right"), np.searchsorted(t, hi, side="left")
    x = np.r_[lo, t[i:j], hi]
    left, right = np.interp([lo, hi], t, y)
    return x, np.r_[left, y[i:j], right]


def energy(t, watts, lo, hi):
    """Input W and ns. Result nJ. Same conversion for A to nC."""
    x, z = interval(t, watts, lo, hi)
    return float(trapezoid(z, x))


def crossings(t, v, level, direction, lo, hi):
    check(direction in (-1, 1) and np.isfinite(level), "undefined crossing")
    x, y = interval(t, v, lo, hi)
    y = (y - level) * direction
    ii = np.flatnonzero((y[:-1] < 0) & (y[1:] >= 0))
    return (x[ii] - y[ii] * (x[ii + 1] - x[ii]) / (y[ii + 1] - y[ii])).tolist()


def validate_grid(t, ps, stop=400):
    check(
        ps in STEPS
        and t.ndim == 1
        and len(t) >= 2
        and np.isfinite(t).all()
        and t[0] == 0
        and stop <= t[-1] <= stop + 1e-9,
        "clock endpoints",
    )
    d = np.diff(t)
    check(np.all(d > 0) and d.max() <= ps * 0.001 + 1e-9, "unordered or excessive timestep")


def kcl(c, q):
    return float(
        max(
            np.max(abs((c["supply_v"] - q["drain_v"]) / c["load_ohm"] - q["drain_a"])),
            np.max(abs((q["command_v"] - q["gate_v"]) / c["gate_ohm"] - q["gate_a"])),
        )
    )


def signals(c, ps, data, half=100):
    check(half in (100, 400, 800), "unregistered half interval")
    check(data.ndim == 2 and data.shape[1] == 6 and np.isfinite(data).all(), "switch trace")
    q = dict(zip(CHANNELS, data.T, strict=True))
    t = q["time_ns"] = q["time_ns"] * 1e9
    validate_grid(t, ps, 4 * half)
    for name in ("drain_a", "gate_a"):
        q[name] = -q[name]  # currents through voltage sources are positive into the source
    edge = c["edge_ns"]
    expected = np.interp(
        t % (2 * half),
        [0, 25, 25 + edge, half + 25, half + 25 + edge, 2 * half],
        [0, 0, 4.5, 4.5, 0, 0],
    )
    err = float(abs(expected - q["command_v"]).max())
    check(err <= 1e-6, "shifted or wrong excitation")
    k = kcl(c, q)
    check(k <= 1e-6, "pin current sign, resistance or unit error")
    return q, dict(
        kcl_a=k, command_error_v=err, max_step_ps=float(np.diff(t).max() * 1000), rows=len(data)
    )


def holds(half):
    if half == 100:
        return SW["steady_windows_ns"]
    return [[5, 20], [half + 5, half + 20], [2 * half - 15, 2 * half]]


def windows(t, q, half):
    out = {}
    for name, (a, b) in zip(("off", "on", "tail"), holds(half), strict=True):
        row = {}
        for key in ("drain_v", "gate_v", "command_v", "drain_a", "gate_a"):
            x, y = interval(t, q[key], a, b)
            row[key] = float(trapezoid(y, x) / (b - a))
            row[key + "_pp"] = float(np.ptp(y))
        out[name] = row
    return out


def timings(t, q, w, half):
    events, levels = {}, {}
    for key, label in (("drain_v", "d"), ("gate_v", "g"), ("command_v", "cmd")):
        old, new = w["off"][key], w["on"][key]
        sign = -1 if label == "d" else 1
        check(sign * (new - old) > 0, "no device swing")
        for percentage in (10, 90):
            level = min(old, new) + abs(new - old) * percentage / 100
            levels[f"{label}{percentage}"] = level
            for side, direction, a, b in (
                ("on", sign, 25, half + 25),
                ("off", -sign, half + 25, 2 * half),
            ):
                events[f"{side}_{label}{percentage}"] = crossings(t, q[key], level, direction, a, b)

    def elapsed(end, start):
        if events[end] and events[start]:
            return events[end][0] - events[start][0]
        return None

    return dict(
        td_on_ns=elapsed("on_d90", "on_g10"),
        rise_ns=elapsed("on_d10", "on_d90"),
        td_off_ns=elapsed("off_d10", "off_g90"),
        fall_ns=elapsed("off_d90", "off_d10"),
        command_td_on_ns=elapsed("on_d90", "on_cmd10"),
        command_td_off_ns=elapsed("off_d10", "off_cmd90"),
        crossings_ns=events,
        levels_v=levels,
        recrossings=sum(max(0, len(v) - 1) for v in events.values()),
        missing=[key for key, vs in events.items() if not vs],
    )


def areas(t, q, c, half):
    vd, vg, cmd, i, g = (q[k] for k in CHANNELS[1:])
    pd, pg = vd * i, vg * g
    power = pd + pg
    source = c["supply_v"] * i + cmd * g
    load = c["load_ohm"] * i * i
    resistor = c["gate_ohm"] * g * g
    piecewise = make_interp_spline(t, power, k=1)

    def work(a, b):
        row = {
            key + "_nj": energy(t, y, a, b)
            for key, y in (
                ("drain", pd),
                ("gate", pg),
                ("abs_drain", abs(pd)),
                ("abs_gate", abs(pg)),
                ("pin", power),
                ("source", source),
                ("load", load),
                ("resistor", resistor),
            )
        }
        row["residual_nj"] = row["source_nj"] - row["load_nj"] - row["resistor_nj"] - row["pin_nj"]
        row["spline_nj"] = float(piecewise.integrate(a, b))
        return row

    cycle = work(0, 2 * half)
    turn_on, turn_off = work(25, 85), work(25 + half, 85 + half)
    ref = 0.0
    ref_alt = 0.0
    for a, b in holds(half)[:2]:
        ref += half * energy(t, power, a, b) / (b - a)
        ref_alt += half * float(piecewise.integrate(a, b)) / (b - a)
    excess = cycle["pin_nj"] - ref
    alt = cycle["spline_nj"] - ref_alt
    rows = (cycle, turn_on, turn_off)
    return dict(
        cycle=cycle,
        turn_on=turn_on,
        turn_off=turn_off,
        excess_nj=excess,
        steady_nj=ref,
        spline_excess_nj=alt,
        area_error_nj=max(abs(excess - alt), *(abs(v["pin_nj"] - v["spline_nj"]) for v in rows)),
        residual_nj=cycle["residual_nj"],
        max_abs_residual_nj=max(abs(v["residual_nj"]) for v in rows),
    )


def analyze_cycle(c, q, index, half=100):
    check(half in (100, 400, 800), "unregistered half interval")
    check(index in (0, 1), "bad cycle index")
    t = q["time_ns"] - 2 * half * index
    w = windows(t, q, half)
    volts = ("drain_v", "gate_v")
    ends = {k: np.interp([0.0, 2 * half], t, q[k]).tolist() for k in volts}
    drift = max(row[key + "_pp"] for key in volts for row in w.values())
    return dict(
        index=index,
        windows=w,
        ends_v=ends,
        boundary_v=max(abs(b - a) for a, b in ends.values()),
        off_drift_v=abs(w["tail"]["drain_v"] - w["off"]["drain_v"]),
        off_gap_v=c["supply_v"] - w["off"]["drain_v"],
        window_pp_v=drift,
        window_warning=drift > GATES["settled_cycle_v"],
        **timings(t, q, w, half),
        **areas(t, q, c, half),
    )


def analyze(c, ps, data, half=100):
    q, stats = signals(c, ps, data, half)
    return dict(
        ps=ps, startup=analyze_cycle(c, q, 0, half), second=analyze_cycle(c, q, 1, half), **stats
    )


def compare(c, coarse, fine):
    check([coarse["ps"], fine["ps"]] == STEPS, "wrong step pair")
    low, high = coarse["second"], fine["second"]
    delta = {}
    reasons = []
    for key in ALL_TIMES:
        if low[key] is None or high[key] is None:
            delta[key] = None
            reasons.append("missing_" + key)
        else:
            delta[key] = high[key] - low[key]
            if abs(delta[key]) > GATES["grid_time_abs_ns"]:
                reasons.append("grid_" + key)
    diff = high["excess_nj"] - low["excess_nj"]
    budget = GATES["grid_excess_abs_nj"] + GATES["grid_excess_relative"] * abs(high["excess_nj"])
    if abs(diff) > budget:
        reasons.append("grid_excess")
    for name, row in (("coarse", low), ("fine", high)):
        for key, bound in (
            ("boundary_v", "settled_cycle_v"),
            ("max_abs_residual_nj", "abs_energy_residual_nj"),
            ("area_error_nj", "abs_area_check_nj"),
        ):
            if row[key] > GATES[bound]:
                reasons.append(f"{name}_{key}")
    return dict(
        cell=c,
        coarse=coarse,
        fine=fine,
        delta_ns=delta,
        delta_excess_nj=diff,
        grid_excess_budget_nj=budget,
        p6_scale_nj=20000 * c["target_a"],
        reasons=reasons,
        grid_ok=not reasons,
    )
