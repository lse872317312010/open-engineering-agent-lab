"""Necessary mechanical work test for the final 200 speed samples."""

import math

import numpy as np
from envelope import MAG, POLES, J, bernstein, phase_q, torque_ceiling
from limits_config import CFG, FIX, HERE, PLAN, SPEC, check, read

WINDOW_CONTRACT = HERE / "window-contract.json"
GOAL = read(WINDOW_CONTRACT)


def forced_change(lo, hi, count):
    """Largest unavoidable energy excursion over any contiguous subarc, for each origin."""
    best = np.zeros_like(lo, dtype=float)
    check(np.all(lo <= hi) and 0 <= count <= len(lo), "invalid energy intervals")
    for lower in (lo, -hi):
        gain = np.zeros_like(best)
        for offset in range(count):
            gain = np.maximum(0, gain + np.roll(lower, -offset))
            best = np.maximum(best, gain)
    return best


def barriers(tables, grid):
    n = grid["per_degree"]
    angles = np.arange(90 * n + 1) / n
    d = np.linspace(-0.6, 0.6, grid["d_strips"] + 1)
    phi = tables["zero"] + POLES * np.deg2rad(angles[:-1] + 0.5 / n)
    pad = np.full_like(phi, MAG * POLES * math.radians(0.5 / n))
    coefficients = bernstein(tables["torque"], angles)
    signed = {}
    for sign in (-1, 1):
        cap = phase_q(phi, pad, sign, d)
        signed[sign] = torque_ceiling(coefficients, d, cap, sign) + 1e-10
    return signed, float(np.max(abs(coefficients))) + 1e-10


def evaluate_band(setup, grid, signed, torque_max):
    target = setup["initial_rad_s"] + setup["increment_rad_s"]
    speed = abs(target)
    direction = math.copysign(1, target)
    period = CFG["period_s"]
    b = 1e-5
    ratio = period / (2 * J)
    load = direction * setup["load_nm"]
    e = SPEC["speed_score"]["peak_max_rad_s"]
    # Across one sample interval any interior instant is within T/2 of a scored
    # endpoint. The unknown peak speed itself appears in the damping term.
    delta = (e + ratio * (torque_max + abs(load) + b * speed)) / (1 - ratio * b)
    arc = max(0, speed - delta) * period * (SPEC["speed_score"]["tail_ticks"] - 1)
    n = grid["per_degree"]
    count = max(0, math.floor(math.degrees(arc) * n) - 1)
    dx = math.radians(1 / n)
    high = (signed[direction] - load) * dx
    low = (-signed[-direction] - load - b * (speed + delta)) * dx
    if direction < 0:
        low, high = low[::-1], high[::-1]
    demand = forced_change(low, high, count)
    possible = 2 * J * speed * delta
    return dict(
        delta_rad_s=delta,
        min_arc_deg=math.degrees(arc),
        cells=count,
        interval_deg=count / n,
        allowed_j=possible,
        forced_j=float(min(demand)),
        blocked=bool(min(demand) > possible + GOAL["excess_j"]),
    )


def window_checks(tables):
    results = {k: [] for k in GOAL["fixtures"]}
    for grid in PLAN["resolutions"]:
        signed, peak = barriers(tables, grid)
        for name, values in results.items():
            setup = FIX[name] if name in FIX else SPEC["fixtures"][name]
            values.append(evaluate_band(setup, grid, signed, peak))
    return {k: dict(levels=v, excluded=all(o["blocked"] for o in v)) for k, v in results.items()}
