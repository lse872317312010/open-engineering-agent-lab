"""Evaluate the predeclared direction/step diagnostic without changing registered gates."""

import numpy as np
from acquisition import check
from measure import crossings
from sweep import OP, UV


def terminals(data):
    check(data.ndim == 2 and data.shape[1] == 7 and np.isfinite(data).all(), "tied port matrix")
    _, v, d, g, drain, gate, common = data.T
    check(np.max(abs(v - d)) <= 1e-8 and np.max(abs(v - g)) <= 1e-8, "tied terminals")
    check(np.max(abs(drain + gate + common)) <= 1e-9, "branch balance")
    return v, drain


def sweep_point(samples, step, direction):
    check(direction in ("up", "down") and step in UV, "sweep definition")
    v, i = terminals(samples if direction == "up" else samples[::-1])
    n = round(20000 / step) + 1
    check(
        len(v) == n and np.max(abs(v - np.linspace(1.24, 1.26, n))) < 1e-9,
        "missing or shifted sweep endpoint",
    )
    hits = crossings(v, i, 250e-6, 1, v[0], v[-1])
    check(len(hits) == 1, "ambiguous local crossing")
    return hits[0]


def diagnose(data, voltage):
    if len(data) != 11:
        return dict(sufficient=False, reason="incomplete_sweep")
    v, i = terminals(np.vstack([data[k] for k in OP]))
    check(
        len(v) == 3 and np.max(abs(v - voltage - np.arange(-1, 2) * 1e-6)) < 1e-9,
        "reverse OP voltages",
    )
    check(i[0] < 250e-6 < i[-1], "OP bracket")
    ref = float(np.interp(250e-6, i[::2], v[::2]))
    gates = dict(center=bool(abs(i[1] - 250e-6) <= 50e-9), direct=abs(ref - voltage) <= 1e-6)
    levels = []
    for step in UV:
        up, down = (sweep_point(data[f"{key}_{step}"], step, key) for key in ("up", "down"))
        row = dict(
            step_uv=step,
            up_v=up,
            down_v=down,
            up_error_v=up - ref,
            down_error_v=down - ref,
            midpoint_error_v=(up + down) / 2 - ref,
        )
        gates[f"opposite_{step}"] = (up - ref) * (down - ref) < 0
        if levels:
            for key in ("up", "down"):
                err = row[key + "_error_v"]
                ratio = abs(levels[-1][key + "_error_v"] / err) if err != 0 else None
                row[key + "_reduction"] = ratio
                gates[key + "_refine_" + str(step)] = ratio is not None and 5 <= ratio <= 20
        levels.append(row)
    gates["last"] = max(abs(levels[-1][k]) for k in ("up_error_v", "down_error_v")) < 2e-6
    gates["midpoint"] = abs(levels[-1]["midpoint_error_v"]) < 2e-7
    return dict(
        sufficient=all(gates.values()),
        gates=gates,
        op_v=v.tolist(),
        op_a=i.tolist(),
        reference_v=ref,
        levels=levels,
    )
