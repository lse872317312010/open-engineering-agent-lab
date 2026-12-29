"""Numerical mechanical-work check on Zhang's retained current-clock CSVs."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from drive import MAIN, require

from oeal.paper_pipeline import _write_json


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def balance(x, jm, jl, stiffness, kt):
    """Use measured iq, physical speeds and one-sided load. No torque requests."""
    m, load = x["motor_speed_rad_s"], x["load_speed_rad_s"]
    twist = x["motor_angle_rad"] - x["load_angle_rad"]
    energy = .5*(jm*m*m+jl*load*load+stiffness*twist*twist)
    t = x["time_s"]
    dt = np.diff(t)
    require(np.max(abs(dt-50e-6)) < 3e-16, "wrong work grid")
    power = kt*x["iq_a"]*m
    motor = np.cumsum(.5*dt*(power[:-1]+power[1:]))
    external = np.cumsum(.5*dt*(load[:-1]+load[1:])*x["load_nm"][:-1])
    residual = energy[1:]-energy[0]-motor+external
    wrong = residual-2*external
    scale = float(np.max(energy))
    error = float(np.max(abs(residual)))
    reversed_error = float(np.max(abs(wrong)))
    # A posteriori regression band for this trapezoidal check, not a solver error bound.
    require(0. < scale and error < .001*scale and reversed_error > scale,
            "mechanical work or load sign mismatch")
    return dict(peak_stored_j=scale, final_stored_j=float(energy[-1]),
                motor_work_j=float(motor[-1]), resisting_work_j=float(external[-1]),
                max_running_residual_j=error, relative_to_peak_energy=error/scale,
                wrong_load_sign_max_j=reversed_error)


def evaluate(root):
    data = json.loads((root/"result.json").read_bytes())
    require(data["base"] == MAIN and data["doi"] == "10.3390/machines13070573"
            and set(data["partitions"]) == {"normal", "stress"}, "identity")
    results = {}
    for part, doc in data["partitions"].items():
        for key, run in doc["runs"].items():
            trace = run["trace"]
            f = root/part/"zhang"/(key+".csv")
            require(f.name == key+".csv" and trace["csv"] == f.name
                    and sha(f) == trace["csv_sha256"], "changed raw file")
            raw = np.loadtxt(f, delimiter=",", skiprows=1)
            require(raw.shape == (12001, 41) and np.isfinite(raw).all(), "incomplete data")
            x = dict(zip(trace["columns"], raw.T, strict=True))
            p = doc["settings"]["cases"][key]
            motor, joint = p["motor"], p["joint"]
            kt = 1.5*motor["pole_pairs"]*motor["flux_linkage_wb"]
            require(joint["ratio"] == 1. and kt == .315 and joint["damping_nms"] == 0.
                    and np.array_equal(x["load_nm"], kt*(x["time_s"] >= .3)), "lossless port")
            check = balance(x, motor["inertia_kg_m2"], joint["load_inertia_kg_m2"],
                            joint["stiffness_nm_per_rad"], kt)
            results[key] = dict(check, csv_sha256=trace["csv_sha256"])
    require(len(results) == 12, "missing runs")
    return dict(main=MAIN, doi=data["doi"], scientific_acceptance="not_evaluated",
                scope="50 us mechanical trapezoids only. No electrical power comparison.",
                tolerance="post-run diagnostic, max discrepancy <0.1% of peak mechanical energy",
                script_sha256=sha(Path(__file__)), result_sha256=sha(root/"result.json"),
                runs=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    value = evaluate(args.output)
    if args.verify:
        require(json.loads(args.report.read_bytes()) == value, "work report changed")
    else:
        require(not args.report.exists(), "choose new report")
        _write_json(args.report, value)
    print(sha(args.report), "mechanical energy, 12 cases")
