"""Checks against the worked example, marked data and estimated plot coordinates."""

import csv
import math
from dataclasses import replace
from statistics import median

from oeal.transforms import clarke, inverse_clarke, inverse_park, park


def _read(pixel, bounds, axis):
    lo, hi = bounds
    if not min(lo, hi) <= pixel <= max(lo, hi) or hi == lo or axis[1] <= axis[0]:
        raise ValueError("invalid figure calibration")
    return axis[0] + (pixel - lo) * (axis[1] - axis[0]) / (hi - lo)


def _endpoint(value, pixel, bounds, axis):
    reference = _read(pixel, bounds, axis)
    tolerance = 5 * abs((axis[1] - axis[0]) / (bounds[1] - bounds[0]))
    return {
        "estimated_from_plot": reference,
        "model": value,
        "delta": value - reference,
        "resolution_5px": tolerance,
        "within_5px": abs(value - reference) <= tolerance,
    }


def _identification(data, motor):
    # Eqs. (2)–(3). OEAL scales by 2/3, while Eq. (2) scales by 2.
    if data["iq_standstill_a"] != 0:
        raise ValueError("Eq. (13) requires zero standstill q current")
    angle = data["theta_rad"]
    phases = inverse_clarke(*inverse_park(data["id_near_zero_a"], data["iq_standstill_a"], angle))
    signs = [1 if phase >= 0 else -1 for phase in phases]
    dd = 3 * park(*clarke(*signs)[:2], angle)[0]
    corrected = data["vd_command_v"] + dd * data["vdead_v"]
    slope = data["slope_sign"] * 2 * data["frequency_hz"] * data["id_peak_a"]
    q = data["iq_a"]
    omega = motor.p * data["speed_rpm"] * math.tau / 60
    if slope >= 0 or q * omega <= 0:
        raise ValueError("invalid slope or unobservable q inductance")
    vd = _read(
        data["figure5b_mean_row_px"], data["figure5b_bottom_top_px"], data["figure5b_vd_axis_v"]
    )
    return {
        "dd": dd,
        "ld_printed_pi_h": corrected / (data["printed_pi"] * slope),
        "ld_exact_pi_h": corrected / (math.pi * slope),
        "figure3_fit_minus_marker_wb": motor.flux(q) - data["figure3_flux_wb"],
        "figure6_fit_minus_marker_h": motor.lq(q) - data["figure6_lq_h"],
        "figure5b_approx_vd_v": vd,
        "figure5b_assumed_electrical_rad_s": omega,
        "eq7_approx_lq_from_plot_h": vd / (-q * omega),
        "eq7_required_vd_for_figure6_v": -q * omega * data["figure6_lq_h"],
    }


def _markers(figures, motors, output):
    summaries = {}
    with (output / "fit_markers.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "figure",
                "motor",
                "quantity",
                "unit",
                "x_px",
                "y_px",
                "iq_a",
                "plot_estimate",
                "published_fit",
                "fit_minus_estimate",
            ]
        )
        for name, fig in figures.items():
            index, quantity = fig["motor"], fig["quantity"]
            model = motors[index - 1]
            transform, unit = {"flux_wb": (model.flux, "Wb"), "lq_h": (model.lq, "H")}[quantity]
            frame = fig["frame_px"]
            errors = []
            for x, y in fig["points_px"]:
                q = _read(x, frame[:2], fig["iq_axis_a"])
                observed = _read(y, frame[2:], fig["ordinate"])
                value = transform(q)
                errors.append(value - observed)
                writer.writerow([name, index, quantity, unit, x, y, q, observed, value, errors[-1]])
            summaries[name] = {
                "unit": unit,
                "count": len(errors),
                "rmse": math.hypot(*errors) / len(errors) ** 0.5,
                "max_abs_error": max(map(abs, errors)),
            }
    return summaries


def _trajectory(fig, primary, nominal, overlap, output):
    """Additional, post-hoc digitization of red scheme 3. No parameter refit."""
    frame = fig["frame_px"]
    x_axis, q_axis = fig["id_axis_a"], fig["iq_axis_a"]
    lo, hi = overlap
    tol = 5*(x_axis[1]-x_axis[0])/(frame[1]-frame[0])
    errors, inverse = [], []
    with (output/"scheme3_figure14.csv").open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["x_px", "y_px", "iq_a", "observed_id_a", "identified_id_a",
                         "nominal_id_a", "identified_delta_a", "nominal_delta_a", "implied_ld_h"])
        for x, y in fig["scheme3_xy_px"]:
            q = _read(y, frame[2:], q_axis)
            current = _read(x, frame[:2], x_axis)
            if not (lo <= q <= hi and -q < current < 0):
                raise ValueError("out-of-range red marker")
            v, w = primary.direct_at_q(q), nominal.direct_at_q(q)
            a, b, c = primary.abc(q)
            # Eq. (20) is affine in Ld. Invert only as a diagnostic per pixel row.
            implied = primary.ld - (a*current**2+b*current+c)/(current**2-q**2)
            writer.writerow([x, y, q, current, v, w, v-current, w-current, implied])
            errors.append((abs(v-current), abs(w-current)))
            inverse.append(implied)
    a, b = zip(*errors, strict=True)
    return {
        "scope": "Post-hoc graphical diagnostic. Pixel rows overlap. No fitted values reused.",
        "visible_rows": len(errors), "resolution_5px_a": tol,
        "identified_mae_a": sum(a)/len(a), "nominal_mae_a": sum(b)/len(b),
        "identified_within_5px": sum(x <= tol for x in a),
        "nominal_within_5px": sum(x <= tol for x in b),
        "nominal_closer": sum(y < x for x, y in errors),
        "implied_ld_median_h": median(inverse),
    }


def compare(inputs, motors, rated, sensitivity, output):
    trajectory = inputs["trajectory14"]
    frame = trajectory["frame_px"]
    q = _read(trajectory["interior_y_px"], frame[2:], trajectory["iq_axis_a"])
    lo, hi = inputs["motors"][1]["approx_common_iq_support_a"]
    if not lo <= q <= hi:
        raise ValueError("interior figure reference outside fit overlap")
    nominal = replace(motors[1], ld=inputs["motors"][1]["nominal_ld_h"])
    figure14 = {}
    for s, (x, y) in enumerate(trajectory["scheme_end_px"], 1):
        d_axis = x, frame[:2], trajectory["id_axis_a"]
        q_axis = y, frame[2:], trajectory["iq_axis_a"]
        inner_axis = trajectory["scheme_interior_x_px"][s - 1], *d_axis[1:]
        figure14[str(s)] = {
            "id_a": _endpoint(rated[2, s]["id_a"], *d_axis),
            "iq_a": _endpoint(rated[2, s]["iq_a"], *q_axis),
            "nominal_ld_id_a": _endpoint(sensitivity[2, s][0], *d_axis),
            "nominal_ld_iq_a": _endpoint(sensitivity[2, s][1], *q_axis),
            "interior_iq_a": q,
            "interior_id_a": _endpoint(motors[1].scheme(s).direct_at_q(q), *inner_axis),
            "interior_nominal_ld_id_a": _endpoint(nominal.scheme(s).direct_at_q(q), *inner_axis),
        }
    torque = {}
    for name, fig in inputs["torque_endpoints"].items():
        i = fig["motor"]
        torque[name] = _endpoint(
            rated[i, 3]["torque_nm"], fig["red_y_px"], fig["bottom_top_px"], fig["axis_nm"]
        )
        torque[name]["nominal_ld_sensitivity_nm"] = sensitivity[i, 3][2]
    return {
        "status": "Approximate graphical reads. Disagreements remain unresolved.",
        "identification": _identification(inputs["motor1_identification"], motors[0]),
        "fit_markers": _markers(inputs["fit_markers"], motors, output),
        "figure14": figure14,
        "figure14_red_sweep": _trajectory(trajectory, motors[1], nominal, (lo, hi), output),
        "torque_endpoints": torque,
        "reported_max_gain_pct": [m["reported_gain_pct"] for m in inputs["motors"]],
        "gain_scope": "Model gains are rated-point comparisons against a reconstructed baseline. "
        "The published maxima are experimental claims.",
    }
