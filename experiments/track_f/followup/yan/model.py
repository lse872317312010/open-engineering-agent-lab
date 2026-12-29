"""Static cross-checks of Yan et al. Eqs. (1), (16), (19)–(21), Tables 1–2."""

import csv
import hashlib
import json
import math
from dataclasses import replace
from pathlib import Path
from statistics import fmean

from experiments.track_f.yan.model import DOI, Fit, _TorquePoint, current_pair
from oeal.foc import average_svpwm, decoupling_voltage
from oeal.models.pmsm import PMSMState
from oeal.transforms import clarke

from .gain import certify
from .native import run_native
from .trajectory import diagnose, scale

HERE = Path(__file__).resolve().parent
UNITS = {
    "figure": "index",
    "motor": "index",
    "ld_h": "H",
    "scheme": "index",
    "baseline": "index",
    "phase_peak_a": "A",
    "id_a": "A",
    "iq_a": "A",
    "in_fit_overlap": "0/1",
    "torque_nm": "N m",
    "eq17_nm": "N m",
    "figure_nm": "N m",
    "error_nm": "N m",
}


def _read():
    spec = json.loads((HERE / "input.json").read_text(encoding="utf8"))
    ref = (HERE.parents[1] / "yan" / "input.json").read_bytes()
    if hashlib.sha256(ref).hexdigest() != spec["reference_input_sha256"]:
        raise ValueError("Yan fit or identification inputs changed")
    data = json.loads(ref)
    if data["doi"] != DOI or spec["doi"] != DOI:
        raise ValueError("unexpected source")
    fits = {
        (i, name): replace(Fit.read(m), ld=m[key])
        for i, m in enumerate(data["motors"], 1)
        for name, key in (("identified", "ld_h"), ("nominal", "nominal_ld_h"))
    }
    return spec, data, fits


def _commands(fit, motor, table, identification, index):
    q0 = motor["approx_common_iq_support_a"][0]
    pairs = [
        (fit.c, fit.e),
        (fit.lq(q0), fit.flux(q0)),
        (table["nominal_lq_h"], table["nominal_flux_wb"]),
    ]
    if index == 1:
        pairs.append((identification["figure6_lq_h"], identification["figure3_flux_wb"]))
    for base, (lq, flux) in enumerate(pairs, 1):
        yield 1, base, replace(fit.scheme(1), c=lq, e=flux)
        yield 2, base, replace(fit.scheme(2), e=flux)
    yield 3, 0, fit


def _panels(spec, data, fits):
    for panel in ("10c", "15b", "16c"):
        axes = spec["figures"][panel]
        index = axes["motor"]
        motor = data["motors"][index - 1]
        lo, hi = motor["approx_common_iq_support_a"]
        left, right, bottom, top = axes["frame_px"]
        previous = left
        for x, *ys in spec["pixels"][panel]:
            if not (previous < x < right and len(ys) == 3 and all(top < y < bottom for y in ys)):
                raise ValueError("invalid figure coordinates")
            previous = x
            amp = scale(x, left, right, axes["phase_peak_a"])
            for name in ("identified", "nominal"):
                fit = fits[index, name]
                for scheme, base, law in _commands(
                    fit, motor, spec["table1"][index - 1], data["motor1_identification"], index
                ):
                    observed = scale(ys[scheme - 1], bottom, top, axes["torque_nm"])
                    direct, q = current_pair(law, amp)
                    torque = fit.torque(direct, q)
                    yield {
                        "figure": int(panel[:2]),
                        "motor": index,
                        "ld_h": fit.ld,
                        "scheme": scheme,
                        "baseline": base,
                        "phase_peak_a": amp,
                        "id_a": direct,
                        "iq_a": q,
                        "in_fit_overlap": int(lo <= q <= hi),
                        "torque_nm": torque,
                        "eq17_nm": fit.expanded(direct, q),
                        "figure_nm": observed,
                        "error_nm": torque - observed,
                    }


def _comparison(rows):
    # Keep the *same* supported columns across inductances and command laws.
    for figure in (10, 15, 16):
        panel = [r for r in rows if r["figure"] == figure]
        excluded = {r["phase_peak_a"] for r in panel if not r["in_fit_overlap"]}
        for ld, scheme, base in sorted({(r["ld_h"], r["scheme"], r["baseline"]) for r in panel}):
            group = [
                r for r in panel if (r["ld_h"], r["scheme"], r["baseline"]) == (ld, scheme, base)
            ]
            common = [r for r in group if r["phase_peak_a"] not in excluded]
            yield {
                "figure": figure,
                "ld_h": ld,
                "scheme": scheme,
                "baseline": base,
                "all_columns": len(group),
                "matched_columns": len(common),
                "all_mae_nm": fmean(abs(r["error_nm"]) for r in group),
                "matched_mae_nm": fmean(abs(r["error_nm"]) for r in common),
            }


def _rating(fit, law, table):
    # At zero electrical angle stationary alpha,beta equal rotating d,q at that instant.
    x, q = current_pair(law, fit.limit)
    speed = table["rated_rpm"] * math.pi / 30
    dc, r = table["dc_link_v"], table["nominal_r_ohm"]
    if min(speed, dc, r) <= 0 or r * fit.limit >= dc / math.sqrt(3):
        raise ValueError("no positive voltage margin at standstill")
    point = _TorquePoint(fit.p, fit.ld, fit.lq(q), fit.flux(q))

    def voltage(w):
        fd, fq = decoupling_voltage(point, PMSMState(x, q, w))
        return fd + r * x, fq + r * q

    torque = fit.torque(x, q)
    vd, vq = voltage(speed)
    limit = dc / math.sqrt(3)
    alpha, beta, duties = average_svpwm(vd, vq, dc)
    a, b, _ = clarke(*(dc * v for v in duties))
    if not all(0 <= v <= 1 for v in duties):
        raise ValueError("invalid duty")
    power_error = 1.5 * (vd * x + vq * q - r * fit.limit**2) - speed * torque
    # ||R i + omega_e F||² = (R I)² + 2 R omega_e i.F + omega_e² ||F||².
    a2 = (fit.lq(q) * q) ** 2 + (fit.ld * x + fit.flux(q)) ** 2
    half_b = r * torque / (1.5 * fit.p)
    head = limit**2 - (r * fit.limit) ** 2
    ceiling = head / (half_b + math.sqrt(half_b**2 + a2 * head)) / fit.p
    return {
        "phase_peak_a": fit.limit,
        "id_a": x,
        "iq_a": q,
        "torque_nm": torque,
        "rated_rpm": table["rated_rpm"],
        "vd_v": vd,
        "vq_v": vq,
        "required_v": math.hypot(vd, vq),
        "linear_limit_v": limit,
        "delivered_v": math.hypot(alpha, beta),
        "ceiling_rpm": ceiling * 30 / math.pi,
        "power_error_w": power_error,
        "ceiling_error_v": math.hypot(*voltage(ceiling)) - limit,
        "duty_error_v": math.hypot(a - alpha, b - beta),
    }


def _mixed(fits, motor):
    # A deliberate violation of the shared-Ld hypothesis, on Motor 1.
    actual, other = fits[1, "nominal"], fits[1, "identified"]
    q0 = motor["approx_common_iq_support_a"][1]
    law = replace(other.scheme(1), c=other.lq(q0), e=other.flux(q0))
    x, q = current_pair(law, actual.limit)
    fixed = actual.torque(x, q)
    optimal = actual.torque(*current_pair(actual, actual.limit))
    return {
        "q0_a": q0,
        "baseline_ld_h": law.ld,
        "map_ld_h": actual.ld,
        "phase_peak_a": actual.limit,
        "baseline_id_a": x,
        "baseline_iq_a": q,
        "baseline_nm": fixed,
        "full_nm": optimal,
        "gain_pct": 100 * (optimal / fixed - 1),
    }


def _write(path, rows):
    with path.open("x", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(output: Path) -> dict:
    spec, data, fits = _read()
    rows = list(_panels(spec, data, fits))
    _write(output / "trace.csv", rows)
    comparisons = list(_comparison(rows))
    _write(output / "panels.csv", comparisons)
    ratings = []
    for (i, _), fit in fits.items():
        for scheme in (1, 2, 3):
            point = _rating(fit, fit.scheme(scheme), spec["table1"][i - 1])
            lo, hi = data["motors"][i - 1]["approx_common_iq_support_a"]
            ratings.append(
                {
                    "motor": i,
                    "ld_h": fit.ld,
                    "scheme": scheme,
                    "in_fit_overlap": int(lo <= point["iq_a"] <= hi),
                    **point,
                }
            )
    _write(output / "ratings.csv", ratings)
    bounds = certify(spec, fits, data["motor1_identification"], output)
    mixed = _mixed(fits, data["motors"][0])
    trajectory = diagnose(spec, fits, data["motors"][1], output)
    native_metrics, native_checks, native_fields = run_native(spec, data, fits, output)
    metrics = {
        **native_metrics,
        "trace_rows": len(rows),
        "outside_fit_overlap": sum(1 - r["in_fit_overlap"] for r in rows),
        "max_torque_error_nm": max(abs(r["torque_nm"] - r["eq17_nm"]) for r in rows),
        "max_power_error_w": max(abs(r["power_error_w"]) for r in ratings),
        "max_duty_error_v": max(abs(r["duty_error_v"]) for r in ratings),
        "max_ceiling_error_v": max(abs(r["ceiling_error_v"]) for r in ratings),
        "max_clip_error_v": max(
            abs(min(r["required_v"], r["linear_limit_v"]) - r["delivered_v"]) for r in ratings
        ),
        "mixed_ld_gain_pct": mixed["gain_pct"],
        **{f"{k}_gain_ceiling_pct": v for k, v in bounds.items()},
    }
    for panel in ("10c", "15b", "16c"):
        i = spec["figures"][panel]["motor"]
        for name in ("identified", "nominal"):
            row = next(
                r
                for r in comparisons
                if r["figure"] == int(panel[:2])
                and r["ld_h"] == fits[i, name].ld
                and r["scheme"] == 3
            )
            metrics[f"fig{panel}_{name}_scheme3_matched_mae_nm"] = row["matched_mae_nm"]
    return {
        **native_fields,
        "scope": "Equal phase-peak currents on one fitted torque map per motor. "
        "Gain ceilings ignore speed and voltage limits and extend printed fits beyond markers, "
        "especially Motor 2 iq above 3.5 A. Separate synthetic OEAL FOC runs freeze each "
        "target map and approximate fixed speed.",
        "time_semantics": "Independent current circles. Table 1 speed is a separate operating "
        "condition. Native 100 us ticks restart in each 20 ms case. The endpoint repeats "
        "the final command and the residual columns describe the preceding interval.",
        "missing": [
            "Actual rotor inertia, load, PI gains, voltage delay and saturation dynamics.",
            "Fixed calibration current and actual inductance used by each command and prototype.",
            "Instrument records, saturation away from id=0, exact sweep speeds and bus settings.",
            "Voltage-limited commands, dead-time compensation, rotor-position and shaft losses.",
        ],
        "units": UNITS,
        "metrics": metrics,
        "checks": {
            **native_checks,
            "oeal_torque_vs_eq17": metrics["max_torque_error_nm"] < 1e-10,
            "power_identity": metrics["max_power_error_w"] < 1e-8,
            "svpwm_duty_and_clip": max(metrics["max_duty_error_v"], metrics["max_clip_error_v"])
            < 1e-9,
            "ceiling_voltage": metrics["max_ceiling_error_v"] < 1e-9,
            "positive_coefficient_enclosures": len(bounds) == 8 and min(bounds.values()) > 0,
            "shared_ld_negative_control": bounds["m1_nominal"]
            < mixed["gain_pct"]
            < bounds["m1_nominal_mixed"],
        },
        "source_comparison": {
            "figure14": trajectory,
            "mixed_ld_sensitivity": mixed,
            "gain_definition": "100*(T3/T1-1) at equal phase peak, Eq. (16) common map. "
            "For mixed bounds, the named Ld belongs to the map and the other to scheme 1.",
            "gain_domains": [
                {
                    "motor": i,
                    "phase_peak_a": [0.75 * m["rated_a"], m["rated_a"]],
                    "paired_freeze_iq_a": [0, m["rated_a"]],
                    "approx_marker_overlap_iq_a": m["approx_common_iq_support_a"],
                    "reported_pct": m["reported_gain_pct"],
                }
                for i, m in enumerate(data["motors"], 1)
            ],
        },
    }
