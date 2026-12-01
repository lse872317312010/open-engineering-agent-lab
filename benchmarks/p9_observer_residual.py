"""Audit upstream torque estimates at the plant's matching sample instant."""

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from p7_cycle_plant import CyclePlant
from p9_target_loop import TABLE_SHA, sha

from oeal.transforms import clarke


def compare(results, table_path):
    report = json.loads((results / "report.json").read_text())
    if not TABLE_SHA == report["cycle_table_sha256"] == sha(table_path):
        raise ValueError("target field table does not match")
    table = CyclePlant(table_path, report["geometry_zero_rad"])
    ts = report["sample_s"]
    out = {
        "schema": "oeal.p9.target-observer-residual.v1",
        "source_report_sha256": sha(results / "report.json"),
        "field_table_sha256": TABLE_SHA,
        "sample_s": ts,
        "method": (
            "At t=k*Ts the observer operates on measured currents. Its logged data are in "
            "row k+1, and the matching instantaneous field/current data are in row k. "
            "Each arm uses all available control calls, excluding the terminal plant state. "
            "The flux-current fundamental torque, total torque and zero-current torque "
            "all come from the same simulated FE plant. Only the offline evaluator uses "
            "the true shaft angle to add the zero-current torque to the original estimate."
        ),
        "cases": [],
    }
    for case in report["cases"]:
        for name in ("observer_vhz", "observer_vhz_target_gain"):
            run = case["controllers"][name]
            path = results / run["trace_path"]
            if sha(path) != run["trace_sha256"]:
                raise ValueError("trace digest mismatch")
            with path.open(newline="") as stream:
                rows = list(csv.DictReader(stream, delimiter="\t"))
            n = run["completed_steps"]
            if len(rows) != n + 1 or n < 1:
                raise ValueError("need a complete verified trace")
            field, estimate, t_open, fundamental = [], [], [], []
            for k, (state, ctrl) in enumerate(zip(rows[:-1], rows[1:], strict=True)):
                if (
                    int(state["tick"]) != k
                    or int(ctrl["tick"]) != k + 1
                    or not math.isclose(float(state["t_s"]), k * ts, rel_tol=0, abs_tol=1e-12)
                    or not math.isclose(float(ctrl["t_s"]), (k + 1) * ts, rel_tol=0, abs_tol=1e-12)
                ):
                    raise ValueError("target control and plant clocks differ")
                theta = float(state["theta_rad"])
                t_open.append(table.sample((0.0, 0.0), theta).torque_nm)
                ia, ib, _ = clarke(*(float(state[f"i_{phase}_a"]) for phase in "abc"))
                fa, fb = (float(state[f"flux_{coord}_wb"]) for coord in ("alpha", "beta"))
                fundamental.append(1.5 * report["pole_pairs"] * (fa * ib - fb * ia))
                field.append(float(state["torque_nm"]))
                estimate.append(float(ctrl["tau_est_nm"]))
            f, est, op, fund = map(np.asarray, (field, estimate, t_open, fundamental))

            def rms(x):
                if not np.all(np.isfinite(x)):
                    raise ValueError("nonfinite torque")
                return math.sqrt(math.fsum(x * x) / len(x))

            out["cases"].append(
                dict(
                    case=case["key"],
                    arm=name,
                    trace_sha256=run["trace_sha256"],
                    samples=n,
                    aligned_time_range_ms=[0.0, (n - 1) * ts * 1000],
                    estimated_minus_field_range_nm=[float(min(est - f)), float(max(est - f))],
                    corrected_minus_field_range_nm=[
                        float(min(est + op - f)),
                        float(max(est + op - f)),
                    ],
                    estimated_vs_field_rms_nm=rms(est - f),
                    estimated_vs_fundamental_rms_nm=rms(est - fund),
                    observed_plus_open_vs_field_rms_nm=rms(est + op - f),
                    open_torque_initial_nm=t_open[0],
                    open_torque_rms_nm=rms(op),
                )
            )
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("results", "table", "output"):
        cli.add_argument("--" + key, type=Path, required=True)
    args = cli.parse_args()
    data = compare(args.results, args.table)
    args.output.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
