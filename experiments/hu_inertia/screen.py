"""Necessary mechanical bounds for a stepped rotor, before any switched runs."""

import math

import numpy as np
from design import (
    BASE,
    DESIGN,
    GATE,
    LONG,
    PERIOD,
    PLAN,
    STACK,
    START,
    TAIL,
    aggregate,
    check,
    inertia,
    offsets,
)

# isort: split
from audit import MapCheck, map_values
from envelope import load_map
from speed_window import GOAL, barriers, forced_change


def average_bound(signed, per_degree, shifts):
    """Sum independent slice upper bounds. For actual flux queries currents are shared."""
    cells = shifts * per_degree
    check(np.array_equal(cells, np.rint(cells)), "packet not aligned to grid")
    return {
        s: np.mean([np.roll(bound, -int(k)) for k in cells], axis=0) for s, bound in signed.items()
    }


def evaluate(signed, peak, n, mass):
    """Speed is negative in this study. Travel coordinates increase along negative theta."""
    j = inertia(mass)
    speed = -(BASE["initial_rad_s"] + BASE["increment_rad_s"])
    load = -BASE["load_nm"]
    b = 1e-5
    ratio = PERIOD / (2 * j)
    d = (GATE["peak_max_rad_s"] + ratio * (peak + abs(load) + b * speed)) / (1 - b * ratio)
    allowed = 2 * j * speed * d
    shortest = math.degrees(max(0, speed - d) * PERIOD)
    short_deg, long_deg = shortest * (TAIL - 1), shortest * (LONG - START - 1)
    dx = math.radians(1 / n)
    lo = (-signed[1][::-1] - load - b * (speed + d)) * dx
    hi = (signed[-1][::-1] - load) * dx
    short_cells = max(0, math.floor(short_deg * n) - 1)
    # For an arbitrary start, 90+4 deg includes every possible grid-aligned
    # four-degree subarc. This is not true of an arbitrary 90 deg interval.
    brief = float(min(forced_change(lo, hi, short_cells)))
    sustained = float(max(forced_change(lo, hi, 4 * n))) if long_deg >= 94 else 0.0
    threshold = allowed + GOAL["excess_j"]
    return dict(
        per_degree=n,
        delta_rad_s=d,
        allowed_j=allowed,
        short_deg=short_deg,
        long_deg=long_deg,
        short_j=brief,
        extended_j=sustained,
        short_blocked=brief > threshold,
        extended_blocked=sustained > threshold,
    )


def diagnostic(table, count):
    shifts = offsets(count)
    theta = np.radians(np.arange(1800) / 20)

    def response(angle, dq):
        vals = map_values(table, angle, dq)
        return vals[:, 0] + 1j * vals[:, 1], vals[:, 3]

    def read(q):
        return aggregate(response, theta, np.full_like(theta, 1j * q, dtype=complex), shifts)

    flux, cog = read(0)
    kt = read(0.5)[1] - read(-0.5)[1]
    coeff = abs(np.fft.rfft(cog)) * 2 / len(theta)
    return dict(
        packets=count,
        offset_deg=shifts.tolist(),
        length_mm=STACK["length_mm"] / count,
        pm_factor=float(np.cos(4 * np.radians(shifts)).mean()),
        mean_flux_d_wb=float(flux.real.mean()),
        kt_secant_nm_a=float(kt.mean()),
        peak_nm=float(max(abs(cog))),
        rms_nm=float(np.sqrt(np.mean(cog**2))),
        harmonics_nm=coeff[6:37:6].tolist(),
        angle_deg=np.degrees(theta[::2]).tolist(),
        no_load_nm=cog[::2].tolist(),
        torque_per_amp=kt[::2].tolist(),
    )


def decision(levels, key):
    bits = [r[key + "_blocked"] for r in levels]
    return "excluded" if all(bits) else "unresolved" if any(bits) else "open"


def screen(sources):
    from design import CFG

    table = MapCheck(sources / "plant.json.gz", CFG)
    original = load_map(sources)
    grids = [(g["per_degree"], *barriers(original, g)) for g in PLAN["resolutions"]]
    matrix, candidates, diagnostics = [], [], []
    for count in STACK["packets"]:
        diagnostics.append(diagnostic(table, count))
        angles = offsets(count)
        bounds = [(average_bound(s, n, angles), peak, n) for n, s, peak in grids]
        picked = False
        for mass in DESIGN["disk"]["mass_kg"]:
            levels = [evaluate(*entry, mass) for entry in bounds]
            row = dict(
                key=f"stack{count}",
                packets=count,
                mass_kg=mass,
                inertia_kg_m2=inertia(mass),
                levels=levels,
                short=decision(levels, "short"),
                extended=decision(levels, "extended"),
            )
            row["selected"] = row["short"] == "open" and not picked
            if row["selected"]:
                candidates.append(row)
                picked = True
            matrix.append(row)
    return dict(diagnostics=diagnostics, matrix=matrix, shortlist=candidates)


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from design import write

    result = screen(Path(sys.argv[1]))
    write(Path(sys.argv[2]), result)
    print([(r["key"], r["mass_kg"], r["extended"]) for r in result["shortlist"]])
    print([(r["packets"], r["rms_nm"], r["kt_secant_nm_a"]) for r in result["diagnostics"]])
