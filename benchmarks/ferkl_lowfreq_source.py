"""Ferkl source Table 1--3 inertia budget and Fig. 6 display-only low-frequency gate."""
from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction as F
from pathlib import Path

import numpy as np

from benchmarks import ferkl_preload_frf as prior

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/ferkl_preload_frf.py": (
        "e0a9b1798616d40b533147760940d671dbd8e71925dd31cd630f7754ca65312b"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
SOURCE = {
    "doi": prior.DOI,
    "url": prior.SOURCE,
    "edition": "CC BY versioned publisher PDF text and page 8 visual; no local PDF binary",
    "table1_inertia_kg_m2": ["0.232", "0.012", "0.0914", "0.027", "0.0773", "465"],
    "table1_axes": ["rotor", "planetary_input", "coupling", "bevel_input", "pinion", "table"],
    "table1_input_output_ratios": ["1/1", "35/18", "177/37"],
    "table2_reported_kg_m2": [0.383, 0.383, 5.37, 6.14],
    "table3_reported_kg_m2": [0.2, 0.2, 5.74, 6.14],
    "eq6_table_share": "0.935",
    "fig6_per_motor_excitation_Nm": 1,
    "fig6_preload_percent": [0, 20, 40, 60, 70],
    "fig6_display_page": 8,
    "fig6_web_render_px": [1191, 1684],
    "fig6_axis_approx_px": {"x_1_10_100_Hz": [381, 645, 909],
                           "y_minus10_minus80_dB": [156, 525]},
    "fig6_broad_union_boxes": [
        {"frequency_Hz": 1, "approx_x_px": 381, "visible_union_dB": [-60, -44]},
        {"frequency_Hz": 2, "approx_x_px": 460.5, "visible_union_dB": [-68, -35]},
        {"frequency_Hz": 5, "approx_x_px": 565.5, "visible_union_dB": [-49, -35]},
    ],
    "fig6_box_scope": ("Manual conservative whole-color union; approximate log x positions, "
                       "broad visual display bands, not statistical/raw bounds or actual bins."),
    "record_capacity_samples_per_signal": 2048,
    "position_speed_loops_active": False,
    "current_preload_loops_active": True,
    "measurement_clock_and_estimator_available": False,
    "raw_data_public": False,
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(v):
    return (json.dumps(v, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def verify():
    for rel, digest in PINS.items():
        p = ROOT / rel
        if p.resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed Ferkl dependency differs")
    if Path(prior.__file__).resolve() != ROOT / "benchmarks/ferkl_preload_frf.py":
        raise ValueError("unexpected Ferkl module")


def inertia_budget():
    jr, jp, jc, jb, jpin, jt = map(F, SOURCE["table1_inertia_kg_m2"])
    gp, gb, gpin = map(F, SOURCE["table1_input_output_ratios"])
    ratio = gp * gb * gpin
    branch = jr + jp + (jc + jb) / gp**2 + jpin / (gp * gb)**2
    table = jt / ratio**2
    total = 2 * branch + table
    share = F(SOURCE["eq6_table_share"])
    effective = [total * (1 - share) / 2] * 2 + [total * share]
    # Independent kinetic-energy sum at actual component shaft rates, not reuse of Eq2.
    residuals = []
    for speed in map(F, (1, 10, -7)):
        physical_half = sum(j * w**2 / 2 for j, w in zip(
            (jr, jp, jc, jb, jpin), (speed, speed, speed/gp, speed/gp, speed/(gp*gb)),
            strict=True))
        direct = 2*physical_half + jt * (speed/ratio)**2 / 2
        residuals.append(direct - total * speed**2 / 2)
    initial = [branch, branch, table]
    # Numeric component budget preserved while identified distribution is effective, not CAD.
    return {
        "ratio": float(ratio),
        "eq2_total_kg_m2": float(total),
        "eq3_initial_kg_m2": list(map(float, initial)),
        "eq3_initial_table_fraction": float(table/total),
        "eq6_effective_kg_m2": list(map(float, effective)),
        "effective_table_shift_kg_m2": float(effective[2]-table),
        "independent_kinetic_energy_residual_J": list(map(float, residuals)),
        "table2_matches_display_rounding": [
            round(float(v), n) == printed for v, n, printed in zip(
                initial+[total], (3, 3, 2, 2), SOURCE["table2_reported_kg_m2"], strict=True)],
        "table3_matches_display_rounding": [
            round(float(v), n) == printed for v, n, printed in zip(
                effective+[total], (1, 1, 2, 2), SOURCE["table3_reported_kg_m2"], strict=True)],
        "incorrect_unreflected_component_total_kg_m2": float(2*(jr+jp+jc+jb+jpin)+jt),
        "incorrect_once_ratio_reflected_table_kg_m2": float(jt/ratio),
    }


def db(v):
    if not math.isfinite(v) or v <= 0:
        raise ValueError("nonpositive amplitude")
    return 20*math.log10(v)


def inside(v, box):
    return box[0] <= v <= box[1]


def rigid(f, j, ratio):
    if not all(math.isfinite(v) and v > 0 for v in (f, j, ratio)):
        raise ValueError("positive finite frequency, inertia and ratio required")
    # Both 1 Nm torque commands in phase, denominator one motor, Master encoder reflected.
    return 60/(2*math.pi*ratio) * 2/(2*math.pi*f*j)


def run():
    verify()
    budget = inertia_budget()
    total, ratio = budget["eq2_total_kg_m2"], budget["ratio"]
    rows = []
    for source_box in SOURCE["fig6_broad_union_boxes"]:
        f, box = source_box["frequency_Hz"], source_box["visible_union_dB"]
        mag = rigid(f, total, ratio)
        correct = db(mag)
        alternatives = {
            "source_port": correct,
            "wrong_total_torque_denominator": db(mag/2),
            "wrong_unreflected_motor_rpm": db(mag*ratio),
            "wrong_double_reflected_rpm": db(mag/ratio),
            "wrong_rad_s_not_rpm": db(mag*2*math.pi/60),
            "wrong_hz_as_rad_s": db(mag*2*math.pi),
        }
        candidates = []
        for frac in (0., .2, .4, .6, .7):
            for sign in (1, -1):
                _, _, k, b = prior.operating_point(frac, sign)
                gain, error, _ = prior.sweep(k, b, np.array([float(f)]))
                m, table = map(db, (abs(gain[0, 0]), abs(gain[0, 2])))
                candidates.append({
                    "preload_fraction": frac, "master_bias_sign": sign,
                    "zero_preload_outside_identified_fig9_range": frac == 0,
                    "master_rpm_per_Nm_dB": m, "table_rpm_per_Nm_dB": table,
                    "master_inside_whole_union": inside(m, box),
                    "undamped_rigid_master_difference_dB": m-correct,
                    "independent_elimination_relative_error": error,
                })
        rows.append({
            **source_box,
            "rigid_hypothesis_source_port_rpm_per_Nm": mag,
            "rigid_source_port_dB": correct,
            "rigid_inside_whole_union": inside(correct, box),
            "apparent_rigid_inertia_if_source_port_and_hypothesis_kg_m2": [
                total*10**((correct-box[1])/20), total*10**((correct-box[0])/20)],
            "alternative_normalizations": [
                {"name": name, "dB": value, "inside_whole_union": inside(value, box)}
                for name, value in alternatives.items()],
            "existing_local_linear_candidates": candidates,
        })
    return {
        "schema": "oeal.ferkl.lowfreq-source/1",
        "source": SOURCE,
        "source_transcription_sha256": sha(canonical(SOURCE)),
        "runner_sha256": sha(Path(__file__).read_bytes()), "dependencies": PINS,
        "inertia_budget": budget, "rows": rows,
        "local_tangent_frequency_point_count": 30,
        "source_pdf_binary_verified": False,
        "raw_data_verified": False,
        "actual_lp_filter_and_estimator_verified": False,
        "original_numerical_acceptance": False,
        "independent_hardware_acceptance": False,
        "native_physical_time_replay": False,
        "scope": ("Source-defined Table 1--3 energy budget; Fig6 whole-color manual display boxes "
                  "versus rigid body and existing local tangent, no fit. Wrong units/ports may "
                  "overlap, not proof of alternative author normalization. Source speed/position "
                  "loops inactive, current/preload active. Raw applied torque/clock/estimator "
                  "unknown; no author controller/error or hardware claim."),
    }


if __name__ == "__main__":
    print(canonical(run()).decode(), end="")
