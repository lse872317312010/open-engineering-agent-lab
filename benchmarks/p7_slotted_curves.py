"""Measure open-circuit angle and dq-current curves from the original SPMSM_001 FEMM model."""

import argparse
import hashlib
import math
import subprocess
from pathlib import Path

import numpy as np
from p7_angle_reference import periodic_back_emf
from p7_live_field_loop import record, write_json
from p7_live_slotted import DEPTH_M, MODEL_FILE, MODELS, POLE_PAIRS, SlottedXFEMM, cross_check

from oeal.transforms import clarke, inverse_clarke, inverse_park, park

GRID = "grid0-open"
CURRENTS_A = np.linspace(-4., 4., 5)
PERIOD_RAD = 2 * math.pi / POLE_PAIRS
ANGLES_RAD = np.linspace(0., PERIOD_RAD, 13)
EMF_SPEED_RPM = 600.


def quantities(sample, theta_e):
    flux_abc = sample.flux_abc_wb
    d, q = park(*clarke(*flux_abc)[:2], theta_e)
    return {
        "flux_a_wb": float(flux_abc[0]), "flux_b_wb": float(flux_abc[1]),
        "flux_c_wb": float(flux_abc[2]), "flux_d_wb": float(d), "flux_q_wb": float(q),
        "torque_nm": sample.torque_nm,
        "gap_r_t": float(sample.gap_b_t[0]), "gap_t_t": float(sample.gap_b_t[1]),
    }


def measure(field, bundle, output):
    zero = field.solve([0., 0., 0.], 0.)
    cross = cross_check(bundle, zero)
    alpha, beta, _ = clarke(*zero.flux_abc_wb)
    angle_offset = math.atan2(beta, alpha)
    field.save_field(output / "field-open")
    angles = [zero]
    for theta in ANGLES_RAD[1:]:
        angles.append(field.solve([0., 0., 0.], float(theta)))
        print(f"open circuit {math.degrees(theta):g}°", flush=True)

    flux = np.asarray([sample.flux_abc_wb for sample in angles])
    emf = periodic_back_emf(flux[:-1], EMF_SPEED_RPM * 2 * math.pi / 60, PERIOD_RAD)
    emf = np.vstack((emf, emf[0]))
    angle_closure = float(np.linalg.norm(flux[-1] - flux[0]) / np.linalg.norm(flux[0]))
    for theta, sample, e in zip(ANGLES_RAD, angles, emf, strict=True):
        record(output / "open-angle.csv", {
            "theta_mech_deg": math.degrees(theta),
            "theta_elec_deg": math.degrees(POLE_PAIRS * theta + angle_offset),
            **quantities(sample, POLE_PAIRS * theta + angle_offset),
            "emf_a_v": float(e[0]), "emf_b_v": float(e[1]), "emf_c_v": float(e[2]),
        })

    rows = []
    for id_a in CURRENTS_A:
        for iq_a in CURRENTS_A:
            requested = inverse_clarke(*inverse_park(float(id_a), float(iq_a), angle_offset))
            sample = field.solve(requested, 0.) if id_a or iq_a else zero
            rows.append({
                "id_a": float(id_a), "iq_a": float(iq_a),
                "i_a_a": float(sample.current_abc_a[0]), "i_b_a": float(sample.current_abc_a[1]),
                "i_c_a": float(sample.current_abc_a[2]), **quantities(sample, angle_offset),
            })
            if id_a == 0. and iq_a == CURRENTS_A[-1]:
                field.save_field(output / "field-positive-q")
            print(f"loaded id={id_a:+g} A iq={iq_a:+g} A", flush=True)

    shape = (len(CURRENTS_A),) * 2
    flux_d = np.asarray([row["flux_d_wb"] for row in rows]).reshape(shape)
    flux_q = np.asarray([row["flux_q_wb"] for row in rows]).reshape(shape)
    ld = np.gradient(flux_d, CURRENTS_A, axis=0, edge_order=2).ravel()
    lq = np.gradient(flux_q, CURRENTS_A, axis=1, edge_order=2).ravel()
    torque_at_id0 = [row["torque_nm"] for row in rows if row["id_a"] == 0.]
    phase_sum = max(abs(row["i_a_a"] + row["i_b_a"] + row["i_c_a"]) for row in rows)
    checks = {
        "angle_magnetic_closure": angle_closure <= .002,
        "current_grid_complete": len(rows) == 25,
        "phase_current_balance": phase_sum <= 1e-12,
        "positive_diagonal_incremental_inductance": bool(np.all(ld > 0) and np.all(lq > 0)),
        "monotonic_torque_at_zero_id": bool(np.all(np.diff(torque_at_id0) > 0)),
    }
    for row, d, q in zip(rows, ld, lq, strict=True):
        record(output / "load-current.csv", {**row, "ld_diff_h": float(d), "lq_diff_h": float(q)})
    return {
        "passed": all(checks.values()), "checks": checks, "open_angle_samples": len(angles),
        "current_grid_points": len(rows), "open_angle_closure_relative": angle_closure,
        "max_abs_current_sum_a": phase_sum, "open_reference": cross,
        "electrical_angle_offset_rad": angle_offset, "emf_speed_rpm": EMF_SPEED_RPM,
        "angle_period_mechanical_deg": math.degrees(PERIOD_RAD), "model": "PYLEECAN SPMSM_001",
        "model_grid": GRID, "model_template_sha256": MODELS[GRID],
        "model_template_path": f"{GRID}/{MODEL_FILE}",
        "element_count": zero.elements, "depth_m": DEPTH_M, "pole_pairs": POLE_PAIRS,
        "xfemm_calls": field.attempts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xfemm", required=True, type=Path)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    solver = SlottedXFEMM(args.xfemm, args.output / "solver", args.bundle, GRID)
    result = measure(solver, args.bundle, args.output)
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent,
                         capture_output=True, text=True, check=False)
    result["oeal_commit"] = git.stdout.strip() or None
    result["xfemm_binary_sha256"] = hashlib.sha256(args.xfemm.read_bytes()).hexdigest()
    write_json(args.output / "summary.json", result)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
