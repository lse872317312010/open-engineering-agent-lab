"""Independent mechanical work check on the published Wang inner CSVs and terminal states."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.models import MotorParameters
from oeal.multiphysics import JOINT_COLUMNS, JointParameters, joint_energy, joint_terms

BASE = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
ABS_J, REL, MULTIPLE = 1e-6, 1e-4, 10


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def balance(path, params, case):
    m, j = MotorParameters(**params["motor"]), JointParameters(**params["joint"])
    dt = params["current"]["control_period_s"]
    data = np.genfromtxt(path, delimiter=",", names=True, dtype=float)
    fields = JOINT_COLUMNS[1:10]
    initial = np.column_stack([data[name] for name in fields])
    np.testing.assert_array_equal(data["time_s"], np.arange(len(data))*dt)
    np.testing.assert_array_equal(initial[0], params["initial_state"])
    check(len(data) == case["metrics"]["inner_ticks"]
          and len(data)*dt == case["metrics"]["end_time_s"], "missing terminal interval")
    y = np.vstack((initial, [case["terminal"][name] for name in fields]))
    x = y[:, 2:6]
    start, end = (joint_energy(state, m, j) for state in (x[0], x[-1]))
    delta = float(end-start)
    wm, wr = x[:, 1], x[:, 3]
    rate = np.array([joint_terms(state, j)[2] for state in x])
    check(m.d_inductance_h == m.q_inductance_h, "Eq. 23 requires equal inductances here")
    torque = 1.5*m.pole_pairs*m.flux_linkage_wb*y[:, 1]
    np.testing.assert_allclose(torque[:-1], data["te_actual_nm"], rtol=2e-15, atol=1e-14)
    loss = (m.viscous_friction_nms*wm**2+j.load_viscous_nms*wr**2+j.damping_nms*rate**2
            + j.motor_coulomb_nm*wm*np.tanh(wm/j.friction_smoothing_rad_s)
            + j.load_coulomb_nm*wr*np.tanh(wr/j.friction_smoothing_rad_s))

    def work(power, held=1.):
        return .5*dt*math.fsum((power[:-1]+power[1:])*held)

    motor, dissipated = work(torque*wm), work(loss)
    load = data["load_nm"]
    expected = np.where(data["time_s"] >= params["load_step_s"], params["output_load_nm"], 0.)
    np.testing.assert_array_equal(load, expected)
    external = work(wr, load)
    residual = delta-motor+dissipated+external
    reverse = delta-motor+dissipated-external
    tol = ABS_J+REL*abs(delta)
    loaded = bool(np.any(load))
    check(loaded == case["metrics"]["reached_load_step"], "load coverage mismatch")
    check(abs(residual) <= tol and dissipated >= 0., "mechanical balance")
    if loaded:
        check(abs(reverse) > MULTIPLE*tol, "wrong load sign insensitive")
    return dict(initial_j=float(start), final_j=float(end), change_j=delta, motor_work_j=motor,
                loss_j=dissipated, output_work_j=external, residual_j=residual, budget_j=tol,
                reverse_residual_j=reverse, reversed_sign_test="rejected" if loaded else "no_load",
                ticks=len(data), csv_sha256=sha(path))


def evaluate(output):
    result = output/"wang"/"result.json"
    summary = json.loads((output/"summary.json").read_bytes())
    check(sha(result) == summary["result_sha256"], "projection digest")
    r = json.loads(result.read_bytes())
    check(r["synthetic_pin"]["base"] == BASE and r["doi"] == "10.3390/app15105476"
          and len(r["scenarios"]) == 9, "wrong source or coverage")
    cases = {}
    for name, case in r["scenarios"].items():
        key = name+"_inner"
        trace = r["runs"][key]["trace"]
        check(key in case["streams"] and trace["csv"] == key+".csv", "wrong stream")
        cases[name] = balance(result.parent/trace["csv"], r["settings"], case)
        check(cases[name]["csv_sha256"] == trace["csv_sha256"], "CSV digest")
    check(sum(c["reversed_sign_test"] == "rejected" for c in cases.values()) == 8,
          "expected eight loaded and one pre-load guard case")
    return dict(doi=r["doi"], base=BASE, raw_sha256=r["raw_sha256"], result_sha256=sha(result),
                script_sha256=sha(Path(__file__)), scope="native mechanical energy, CSV trapezoids",
                scientific_acceptance="not_evaluated",
                budget=dict(absolute_j=ABS_J, relative_to_abs_change=REL,
                            reversed_sign_min_multiple=MULTIPLE), cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="existing closed-loop result")
    parser.add_argument("--report", type=Path, required=True, help="separate JSON report")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    record = evaluate(args.output)
    text = json.dumps(record, sort_keys=True, indent=2, allow_nan=False)+"\n"
    if args.verify:
        check(args.report.read_bytes() == text.encode(), "energy replay mismatch")
    else:
        with args.report.open("x", encoding="utf-8", newline="\n") as file:
            file.write(text)
    print(json.dumps(dict(sha256=sha(args.report), cases=len(record["cases"]))))
