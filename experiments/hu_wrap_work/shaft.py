"""Signed work on the actual unwrapped trajectory, using the public field map."""

import math

import numpy as np
from scope import SPEC, check

# isort: split
from audit import close
from design import TICKS, TS
from scipy.interpolate import BSpline

RULE = SPEC["work"]
J = RULE["inertia_kg_m2"]
DAMP = RULE["damping_nm_s"]
LIMIT = RULE["residual_j"]
LSB = math.tau / 262144
TERMS = ("electromagnetic", "load", "drag", "kinetic", "zero", "increment", "primitive")


def torque_curve(table):
    spline = table.spline
    return BSpline(spline.t, spline.c[:, 1, 1, 3], spline.k, extrapolate="periodic")


def zero_work(curve, theta):
    """Integrate a periodic angular spline, keeping net work over every full turn."""
    a, b = curve.t[curve.k], curve.t[-curve.k - 1]
    F = curve.antiderivative()
    periods, offset = np.divmod(np.degrees(theta) - a, b - a)
    full = float(F(b) - F(a))
    values = F(a + offset) + periods * full
    return np.radians(values - values[0])


def signed(time, theta, speed, torque, zero, load):
    check(
        time.ndim == 1
        and time.size >= 2
        and all(x.shape == time.shape for x in (theta, speed, torque, zero)),
        "shaft axis",
    )
    dt = np.diff(time)
    check(
        np.all(dt > 0)
        and time[0] == 0
        and all(np.all(np.isfinite(x)) for x in (time, theta, speed, torque, zero)),
        "invalid shaft path",
    )
    angle = np.diff(theta)

    def avg(x):
        return 0.5 * (x[:-1] + x[1:])

    def acc(x):
        return np.r_[0.0, np.cumsum(x)]

    w = avg(speed)
    balance = dict(
        electromagnetic=acc(avg(torque) * angle),
        load=acc(load * angle),
        drag=acc(DAMP * w * angle),
        kinetic=J * (speed**2 - speed[0] ** 2) / 2,
        zero=acc(avg(zero) * angle),
        increment=acc(avg(torque - zero) * angle),
    )
    wm = balance["electromagnetic"]
    residuals = dict(
        shaft=wm - balance["load"] - balance["drag"] - balance["kinetic"],
        split=wm - balance["zero"] - balance["increment"],
        power=wm - acc(avg(torque) * w * dt),
        load=balance["load"] - load * (theta - theta[0]),
        drag=balance["drag"] - acc(DAMP * w * w * dt),
    )
    errors = {k: float(np.max(np.abs(e))) for k, e in residuals.items()}
    check(max(errors.values()) <= LIMIT, "mechanical balance")
    check(np.min(np.diff(balance["drag"])) >= -LIMIT, "negative drag")
    return balance, errors


def maxgap(values):
    k = int(np.argmax(np.abs(values)))
    return dict(tick=k, peak=float(abs(values[k])), signed=float(values[k]))


def evaluate(z, point, table):
    setup = point.setup
    theta = np.r_[math.radians(setup["angle_deg"]), z["edge_theta_rad"]]
    speed = np.r_[setup["initial_rad_s"], z["edge_speed_rad_s"]]
    time = np.r_[0.0, z["edge_end_s"]]
    t0 = torque_curve(table)
    zero = t0(np.degrees(theta))
    torque = np.r_[zero[0], z["edge_torque_nm"]]
    b, e = signed(time, theta, speed, torque, zero, setup["load_nm"])
    b["primitive"] = zero_work(t0, theta)
    quant = np.abs(b["primitive"] - b["zero"])
    idx = int(np.argmax(quant))
    sample = np.searchsorted(z["edge_half"], 2 * np.arange(TICKS + 1))
    close(time[sample], np.arange(TICKS + 1) * TS, 2e-14, "mechanical samples")
    windows = []
    for first, last in RULE["windows_ticks"]:
        i, j = sample[first], sample[last]
        delta = {k: float(y[j] - y[i]) for k, y in b.items()}
        windows.append(
            dict(
                start=first,
                end=last,
                joules=delta,
                travel_rad=float(theta[j] - theta[i]),
                path_rad=float(np.abs(np.diff(theta[i : j + 1])).sum()),
                speed_change_rad_s=float(speed[j] - speed[i]),
                increment_smaller=abs(delta["increment"]) < abs(delta["zero"]),
            )
        )
    compact = {
        k: y[sample]
        for k, y in dict(
            **b,
            angle=theta - theta[0],
            speed=speed,
            torque=torque,
            zero_nm=zero,
            increment_nm=torque - zero,
        ).items()
    }
    return dict(
        k0_j=float(J * speed[0] ** 2 / 2),
        windows=windows,
        errors_j=e,
        quadrature_peak_j=float(quant[idx]),
        quadrature_peak_s=float(time[idx]),
        min_speed_rad_s=float(np.min(speed)),
        max_speed_rad_s=float(np.max(speed)),
        reversed=bool(np.min(speed) < 0 < np.max(speed)),
        max_torque_nm=float(np.max(abs(torque))),
        max_zero_nm=float(np.max(abs(zero))),
        max_increment_nm=float(np.max(abs(torque - zero))),
        period_work_j=float(math.radians(t0.integrate(0.0, 90.0))),
    ), compact


def shaft_pair(x, y, k0):
    deltas = {k: maxgap(y[k] - x[k]) for k in x}
    angle = deltas["angle"]["peak"] / LSB
    w = deltas["electromagnetic"]["peak"]
    limit = RULE["max_energy_fraction"] * float(k0)
    return dict(
        gaps=deltas,
        angle_counts=angle,
        limit_j=limit,
        work_gap_j=w,
        angle_pass=angle <= RULE["max_encoder_counts"],
        work_pass=w <= limit,
        shaft_pass=angle <= RULE["max_encoder_counts"] and w <= limit,
    )
