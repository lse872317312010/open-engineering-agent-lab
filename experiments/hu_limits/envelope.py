"""Outer bounds on signed electromagnetic work for the current-limited field interpolant."""

import gzip
import json
import math

import numpy as np
from limits_config import CFG, FIX, PLAN, SPEC, check
from scipy.interpolate import CubicSpline

# isort: split
from compare_work import angle_grid, budgets, build_map

P = CFG["phase_peak_review_a"]
MAG = 2 * P / math.sqrt(3)
J = SPEC["J_kg_m2"]
POLES = CFG["pole_pairs"]


def bus_integral(time):
    """Integral of the continuous DC voltage ceiling from a 10.8 V start."""
    ceiling = 12.0 + 2 * P
    initial = CFG["bus_v"]
    rate = P / 80e-6
    early = np.minimum(time, (ceiling - initial) / rate)
    return early * (initial + 0.5 * rate * early) + (time - early) * ceiling


def phase_q(phi, pad, sign, d):
    """Upper bound for sign*iq over each d strip, retaining every phase constraint."""
    high = np.full((len(phi), len(d) - 1), MAG)
    # |i_abc|<=P implies |dq|<=MAG. Enlarging P by MAG*dphi covers all
    # electrical angles within dphi of the midpoint (a unit normal rotates).
    for delta in (0, 2 * math.pi / 3, -2 * math.pi / 3):
        axis = phi + delta
        s = sign * np.sin(axis)
        c = (np.sign(s) * np.cos(axis))[:, None]
        # Maximize the RHS of each necessary half-plane independently in d.
        num = (P + pad)[:, None] + np.maximum(c * d[:-1], c * d[1:])
        cap = np.divide(
            num, np.abs(s[:, None]), out=np.full_like(num, np.inf), where=s[:, None] != 0
        )
        high = np.minimum(high, cap)
    return high


def bernstein(table, theta):
    """Four cubic control values per angular interval. No interval crosses a knot."""
    y = table(theta)
    slope = table(theta, 1)
    dt = np.diff(theta)[:, None, None] / 3
    return np.stack([y[:-1], y[:-1] + dt * slope[:-1], y[1:] - dt * slope[1:], y[1:]], axis=1)


def torque_ceiling(coeff, d, cap, sign):
    """Signed torque, bilinear in each current quadrilateral, cubic in angle."""
    check(np.min(np.diff(coeff, axis=-1)) >= 0, "torque not monotone in iq")
    check(len(d) % 2 == 1 and d[len(d) // 2] == 0, "split d at zero")
    # Take the maximum over angular controls after d interpolation. Since
    # every current cell is affine at fixed q, only its d ends are required.
    best = np.full(len(coeff), -np.inf)
    frac = cap / 1.5
    for k in range(4):
        at_zero = sign * coeff[:, k, :, 1]
        gain = sign * coeff[:, k, :, 2 if sign > 0 else 0] - at_zero
        for side in (d[:-1], d[1:]):
            index = (side >= 0).astype(int)
            beta = (side / 0.6 + 1 - index)[None, :]
            value = at_zero[:, index] + frac * gain[:, index]
            upper = at_zero[:, index + 1] + frac * gain[:, index + 1]
            best = np.maximum(best, np.max(value + beta * (upper - value), axis=1))
    return best


def flux_q(tables, theta, travel, sign, initial_speed, load, coeff):
    """Necessary signed flux inequality during the short interval with a time ceiling."""
    q = bernstein(tables["q"], theta)
    psi_min = float(np.min(bernstein(tables["d"], theta)))
    gain = np.diff(q, axis=-1) / 1.5
    check(np.min(gain) > 0 and psi_min > 0, "unexpected flux slopes")
    slope = np.min(gain[:, :, :, 1 if sign > 0 else 0], axis=(1, 2))
    free = np.min(sign * q[:, :, :, 1], axis=(1, 2))
    initial = sign * float(tables["q"](theta[0])[1, 1])

    # Along a strictly monotone launch, work gives an upper speed ignoring
    # drag, then a lower speed accounting for the maximum possible drag.
    x = np.deg2rad(travel)
    torque = float(np.max(np.abs(coeff))) + abs(load)
    omega_max = math.sqrt(initial_speed**2 + 2 * torque * x[-1] / J)
    a = (torque + 1e-5 * omega_max) / J
    radicand = initial_speed**2 - 2 * a * x[1:]
    time = 2 * x[1:] / (abs(initial_speed) + np.sqrt(np.maximum(0.0, radicand)))
    # s*psi_q(t) <= s*psi_q(0) + integral(2Vdc/3+R*MAG)dt - p*psi_d_min*x.
    # Use the latest possible time and the *left* distance of each interval.
    upper = initial + 2 / 3 * bus_integral(time) + 0.45 * MAG * time - POLES * psi_min * x[:-1]
    cap = np.maximum(0, (upper - free) / slope)
    return np.where(radicand > 0, np.minimum(cap, MAG), MAG)


def load_map(source):
    raw = gzip.decompress((source / "plant.json.gz").read_bytes())
    from hashlib import sha256

    check(sha256(raw).hexdigest() == CFG["table_sha256"], "field table checksum")
    plant = json.loads(raw)
    result = {"torque": build_map(plant), "zero": plant["electrical_zero_rad"]}
    for i, axis in enumerate(("d", "q")):
        field = np.asarray([p["values"][i] for p in plant["points"]]).reshape(91, 3, 3)
        field[0] = field[-1] = 0.5 * (field[0] + field[-1])
        result[axis] = CubicSpline(np.arange(91), field, bc_type="periodic")
    return result


def evaluate(tables, setup, grid, *, start=None, speed=None, remaining=15.0):
    """Return kinetic-work ceilings at every grid boundary, in J and mechanical degrees."""
    origin = setup["angle_deg"] if start is None else start
    w = setup["initial_rad_s"] if speed is None else speed
    sign = math.copysign(1, setup["increment_rad_s"])
    load = setup["load_nm"]
    check(sign * w > 0 and 0 < remaining <= 15, "non-monotone initial state")
    x = angle_grid(origin, sign, grid["per_degree"])
    x = np.r_[x[x < remaining - 1e-10], remaining]
    theta = origin + sign * x
    coeff = bernstein(tables["torque"], theta)
    d = np.linspace(-0.6, 0.6, grid["d_strips"] + 1)
    phi = tables["zero"] + POLES * np.deg2rad((theta[1:] + theta[:-1]) * 0.5)
    cap = phase_q(phi, MAG * POLES * np.deg2rad(np.diff(x)) / 2, sign, d)
    initial = 0.5 * J * w * w

    def accumulated(q):
        tau = torque_ceiling(coeff, d, q, sign)
        return np.r_[
            initial, initial + np.cumsum(np.deg2rad(np.diff(x)) * (tau - sign * load + 1e-10))
        ]

    phase = accumulated(cap)
    if start is not None:
        return phase
    voltage = flux_q(tables, theta, x, sign, w, load, coeff)
    both = accumulated(np.minimum(cap, voltage[:, None]))
    _, box = budgets(tables["torque"], x, origin, sign, load, initial, CFG["reference_limit_a"], P)
    check(np.all(phase <= box + 1e-9) and np.all(both <= phase + 1e-9), "non-nested ceilings")
    return dict(x=x, box=box, phase=phase, bus=both, cap=cap.max(axis=1), launch=voltage)


def launch(tables, name):
    setup = FIX[name] if name in FIX else SPEC["fixtures"][name]
    bands = ("box", "phase", "bus")
    minima = []
    for grid in PLAN["resolutions"]:
        result = evaluate(tables, setup, grid)
        minima.append({k: float(min(result[k])) for k in bands})
    decisions = {k: all(m[k] < PLAN["exclusion_j"] for m in minima) for k in bands}
    ids = np.unique(
        np.r_[
            np.arange(0, len(result["x"]), 10),
            np.arange(24),
            [np.argmin(result[k]) for k in bands],
            len(result["x"]) - 1,
        ]
    ).astype(int)
    times = result["x"]
    view = {k: result[k][ids].tolist() for k in ("x", *bands)}
    i = ids[ids < len(times) - 1]
    view.update(
        left_deg=times[i].tolist(),
        phase_cap_a=result["cap"][i].tolist(),
        bus_cap_a=np.minimum(result["launch"], result["cap"])[i].tolist(),
    )
    return dict(minima_j=minima, excluded=decisions, view=view)


def continuation(tables, z):
    setup = FIX["reverse"]
    rows = []
    for ms in PLAN["prefix_ms"]:
        k = int(round(0.001 * ms / CFG["period_s"]))
        theta = math.degrees(z["theta_rad"][k])
        speed = float(z["speed_rad_s"][k])
        distance = setup["angle_deg"] - theta
        if speed >= 0 or distance >= 15:
            break
        ceilings = []
        for grid in PLAN["resolutions"]:
            energy = evaluate(
                tables, setup, grid, start=theta, speed=speed, remaining=15 - distance
            )
            ceilings.append(float(min(energy)))
        rows.append(
            dict(
                ms=ms,
                angle_deg=theta,
                speed_rad_s=speed,
                bus_v=float(z["bus_v"][k]),
                min_j=ceilings,
                excluded=max(ceilings) < PLAN["exclusion_j"],
            )
        )
    return rows
