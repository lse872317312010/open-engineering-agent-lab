"""Offline audit of benchmarks/track_f_synthetic.py's synthetic magnetic_probe.

No fitted Yan parameters. Only steady states on the benchmark's dq quadrant.
The only benchmark call is magnetic_params for a separate native residual.
"""

import csv
import math
from fractions import Fraction
from pathlib import Path

from oeal.models.pmsm import PMSMInput, PMSMState, state_derivative

# Transcribed from magnetic_params and magnetic_probe. Scale the flux and
# saliency polynomials by 2e6 so their coefficients are exact integers.
SCALE = 2_000_000
R, PAIRS, LD, LIMIT = 0.15, 5, 0.0008, 48 / math.sqrt(3)
GRID = 2**50
INPUT = (
    "radius_a", "omega_rad_s", "id_a", "iq_a", "torque_nm", "voltage_v", "feasible",
    "radius_actual_a",
)
UNITS = {
    "radius_a": "A", "omega_rad_s": "rad/s", "id_a": "A", "iq_a": "A",
    "torque_nm": "N*m", "voltage_v": "V", "feasible": "1", "vd_v": "V", "vq_v": "V",
    "limit_v": "V", "margin_v": "V", "base_speed_rad_s": "rad/s",
    "angle_rad": "rad", "bracket_lo_rad": "rad", "bracket_hi_rad": "rad",
    "half_angle_index": "index", "optimal_current_error_a": "A",
    "slope_nm_rad": "N*m/rad", "frozen_slope_nm_rad": "N*m/rad",
    "wrong_speed_voltage_v": "V", "native_rate_a_s": "A/s", "limited_rate_a_s": "A/s",
    "power_residual_w": "W",
}


def _flux(q):
    return 68000 - 500 * q


def _saliency(q):
    return 3400 - 70 * q - q * q


def _stationary(s, q):
    # s dF/dq along the current circle, equal to -dF/d(angle).
    return s * (68000 - 1000 * q) + (3400 - 140 * q - 3 * q * q) * s * s - (
        q * q * _saliency(q)
    )


def _point(radius, index):
    # u = tan(angle/2), s = -id, q = iq. No transcendental sign decisions.
    u = Fraction(index, GRID)
    return 2 * radius * u / (1 + u * u), radius * (1 - u * u) / (1 + u * u)


def _bracket(radius):
    """Unique global maximum of torque for fixed r, id <= 0 and iq >= 0.

    Up to a positive factor F(q) = q*flux(q) + B(q)*s, B=q*D, D=saliency(q),
    s=sqrt(r²-q²). For 0<q<r<=20 the second derivative is

      F'' = -1000 + B''*s - (q/s³)*[(2B'+D)*s² + D*q²].

    B''=-140-6q<0. D>=1600 and 2B'+D=10200-350q-7q²>=400.
    Hence F' strictly decreases from 68000+3400r to negative infinity.
    As u increases, q falls, so s*F' changes sign once from minus to plus.
    The exact bracket is [lo,lo+1]/2^50 in u. Radian fields are displays.
    """
    lo, hi = 0, GRID
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if _stationary(*_point(radius, mid)) < 0:
            lo = mid
        else:
            hi = mid
    if not _stationary(*_point(radius, lo)) < 0 <= _stationary(*_point(radius, hi)):
        raise ArithmeticError("unbracketed synthetic MTPA root")
    return lo


def _read(path):
    points = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        if tuple(next(reader, ())) != INPUT:
            raise ValueError("unexpected magnetic.csv columns")
        for cells in reader:
            r, w, x, q, torque, voltage, feasible, actual = values = tuple(map(float, cells))
            if (not all(map(math.isfinite, values)) or (r, w) in points
                    or r not in range(1, 21) or w not in (50, 300, 900)
                    or not -20 <= x <= 0 <= q <= 20 or x == q == 0
                    or feasible not in (0, 1)):
                raise ValueError("invalid or duplicate synthetic operating point")
            points[int(r), w] = x, q, torque, voltage, feasible, actual
    if len(points) != 60:
        raise ValueError("incomplete synthetic operating grid")
    return points


def _row(benchmark, radius, omega, x, q, lo):
    s = -x
    flux, delta = _flux(q) / SCALE, _saliency(q) / SCALE
    torque = 1.5 * PAIRS * q * (flux + delta * s)
    current = complex(x, q)
    linkage = complex(flux + LD * x, (LD + delta) * q)
    voltage = R * current + 1j * PAIRS * omega * linkage
    # Solve |v|² - limit² = a*w² + 2*b*w - c with mechanical speed w.
    a, b = (PAIRS * abs(linkage)) ** 2, 2 * R * torque / 3
    c = LIMIT**2 - (R * abs(current))**2
    base = c / (math.sqrt(b * b + a * c) + b)
    state = PMSMState(x, q, omega)
    params = benchmark.magnetic_params(q)

    def rate(v):
        derivative = state_derivative(state, PMSMInput(v.real, v.imag, torque), params)
        return math.hypot(derivative.id_a, derivative.iq_a)

    target_s, target_q = _point(radius, Fraction(2 * lo + 1, 2))
    return dict(
        radius_a=radius, omega_rad_s=omega, id_a=x, iq_a=q, torque_nm=torque,
        voltage_v=abs(voltage), feasible=int(abs(voltage) <= LIMIT),
        vd_v=voltage.real, vq_v=voltage.imag, limit_v=LIMIT, margin_v=LIMIT - abs(voltage),
        base_speed_rad_s=base, angle_rad=math.atan2(s, q), bracket_lo_rad=2 * math.atan(lo / GRID),
        bracket_hi_rad=2 * math.atan((lo + 1) / GRID), half_angle_index=lo,
        optimal_current_error_a=math.hypot(s - float(target_s), q - float(target_q)),
        slope_nm_rad=-1.5 * PAIRS * _stationary(s, q) / SCALE,
        frozen_slope_nm_rad=1.5 * PAIRS * ((q * q - s * s) * delta - s * flux),
        wrong_speed_voltage_v=abs(R * current + 1j * omega * linkage),
        native_rate_a_s=rate(voltage),
        limited_rate_a_s=rate(voltage * min(1, LIMIT / abs(voltage))),
        power_residual_w=1.5 * ((voltage * current.conjugate()).real - R * abs(current)**2)
        - torque * omega,
    )


def audit(benchmark, reference_dir: Path, output: Path) -> dict:
    points = _read(reference_dir / "magnetic.csv")
    bounds = {r: _bracket(r) for r in range(1, 21)}
    rows = []
    errors = []
    for (r, w), (x, q, t, v, f, actual) in sorted(points.items()):
        row = _row(benchmark, r, w, x, q, bounds[r])
        rows.append(row)
        errors.append((max(abs(actual - r), abs(math.hypot(x, q) - r)),
                       abs(t - row["torque_nm"]), abs(v - row["voltage_v"]),
                       f != row["feasible"]))
    dr, dt, dv, flags = map(max, zip(*errors, strict=True))
    metrics = dict(
        points=len(rows), infeasible=sum(1 - z["feasible"] for z in rows),
        max_radius_error_a=dr, max_torque_error_nm=dt, max_voltage_error_v=dv,
        max_optimal_current_error_a=max(z["optimal_current_error_a"] for z in rows),
        max_abs_slope_nm_rad=max(abs(z["slope_nm_rad"]) for z in rows),
        min_abs_frozen_slope_nm_rad=min(abs(z["frozen_slope_nm_rad"]) for z in rows),
        max_native_rate_a_s=max(z["native_rate_a_s"] for z in rows),
        max_abs_power_residual_w=max(abs(z["power_residual_w"]) for z in rows),
        min_margin_v=min(z["margin_v"] for z in rows),
        max_margin_v=max(z["margin_v"] for z in rows),
        min_base_speed_rad_s=min(z["base_speed_rad_s"] for z in rows),
        max_base_speed_rad_s=max(z["base_speed_rad_s"] for z in rows),
        wrong_speed_false_feasible=sum(
            z["wrong_speed_voltage_v"] <= LIMIT and not z["feasible"] for z in rows
        ),
    )
    checks = dict(
        current_circle=dr < 1e-11, torque=dt < 1e-11, voltage=dv < 1e-10,
        feasibility_flags=not flags,
        global_quadrant_optima=metrics["max_optimal_current_error_a"] < 1e-9,
        full_derivative=metrics["max_abs_slope_nm_rad"] < 1e-9,
        frozen_derivative_detected=metrics["min_abs_frozen_slope_nm_rad"] > 1e-5,
        shaft_power_balance=metrics["max_abs_power_residual_w"] < 1e-9,
        unconstrained_native_balance=metrics["max_native_rate_a_s"] < 1e-8,
        base_speed_crossing=all(
            (z["omega_rad_s"] <= z["base_speed_rad_s"]) == bool(z["feasible"]) for z in rows
        ),
        clipping_breaks_infeasible_equilibria=metrics["infeasible"] == 40 and all(
            z["limited_rate_a_s"] < 1e-8 if z["feasible"] else z["limited_rate_a_s"] > 1
            for z in rows
        ),
        missing_pole_pairs_detected=metrics["wrong_speed_false_feasible"] == 20,
    )
    with (output / "map.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=UNITS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return dict(
        units=UNITS, checks=checks, metrics=metrics,
        time_semantics="Independent static points ordered by radius then mechanical speed. "
                       "Angles from +q toward -d. No trajectory or time step.",
        scope="Synthetic MTPA before voltage constraints. Positive margin permits steady dq "
              "operation at the indicated current under linear SVPWM with a 48 V bus. "
              "No field weakening, transient model, or paper calibration.",
    )
