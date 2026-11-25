"""Check a withheld native cycle and compare aligned closed-loop period means."""

import argparse
import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from p7_live_field_loop import write_json
from p7_live_slotted import POLE_PAIRS
from p7_local_drive import reduce_run
from p7_slotted_reversal_report import read_point, solve_point

from oeal.transforms import inverse_clarke, inverse_park

TRACE_LIMITS = {"iq_a": 0.03, "mean_mnm": 8.0, "final_speed_rad_s": 0.01}
CYCLE_LIMITS = {"mean_mnm": 8.0, "flux_mwb": 0.15}


def check_trace(native, table):
    if (
        native["backend"] != "xfemm"
        or table["backend"] != "table"
        or native["config"] != table["config"]
    ):
        raise ValueError("use independent field backends and identical inputs")
    pairs = list(zip(native["rows"], table["rows"], strict=True))
    if any(abs(a["end_ms"] - b["end_ms"]) > 1e-10 for a, b in pairs):
        raise ValueError("sample clocks disagree")
    error = {name: max(abs(a[name] - b[name]) for a, b in pairs) for name in ("iq_a", "mean_mnm")}
    error["final_speed_rad_s"] = abs(pairs[-1][0]["speed_rad_s"] - pairs[-1][1]["speed_rad_s"])
    return {
        "error": error,
        "limits": TRACE_LIMITS,
        "passed": all(value <= TRACE_LIMITS[key] for key, value in error.items()),
        "time_ratio": native["runtime_s"] / table["runtime_s"],
    }


def check_cycle(run, table_file, bundle, xfemm, output):
    response = reduce_run(run)
    if response["backend"] != "table":
        raise ValueError("audit a fast trajectory")
    if hashlib.sha256(table_file.read_bytes()).hexdigest() != response["table_sha256"]:
        raise ValueError("use the table recorded by this trajectory")
    data = np.genfromtxt(run / "switching.csv", delimiter=",", names=True)
    loc = np.flatnonzero(data["tick"] == response["rows"][-1]["tick"])
    ids = [loc[0] - 1, *loc]
    solver_hash = hashlib.sha256(xfemm.read_bytes()).hexdigest()
    output.mkdir(parents=True)

    def capture(index):
        row = data[index]
        root = output / f"endpoint-{index}"
        currents = [row[f"i_{phase}_a"] for phase in "abc"]
        angle = math.degrees(row["theta_rad"])
        solve_point(bundle, xfemm, root, angle, currents)
        point = read_point(root, "grid0-open", solver_hash)
        flux = [row[f"flux_{p}_wb"] for p in "abc"]
        return {
            "end_ms": row["end_s"] * 1000,
            "currents_a": currents,
            "angle_deg": angle,
            "table_mnm": row["torque_nm"] * 1000,
            "native_mnm": point["torque_nm"] * 1000,
            "max_flux_delta_mwb": 1000
            * max(abs(x - y) for x, y in zip(flux, point["flux_abc_wb"], strict=True)),
        }

    with ThreadPoolExecutor(max_workers=3) as workers:
        probes = list(workers.map(capture, ids))
    dwell = data["dwell_s"][loc]
    mean = float(
        np.average(
            [
                (a["native_mnm"] + b["native_mnm"]) / 2
                for a, b in zip(probes[:-1], probes[1:], strict=True)
            ],
            weights=dwell,
        )
    )
    delta = {
        "mean_mnm": abs(mean - response["rows"][-1]["mean_mnm"]),
        "flux_mwb": max(p["max_flux_delta_mwb"] for p in probes),
    }
    # A separate static check isolates the command limit at the terminal true position.
    zero = json.loads(table_file.read_text())["electrical_zero_rad"]
    theta = data["theta_rad"][-1]
    limit = -response["config"]["reference_current_limit_a"]
    ideal = inverse_clarke(*inverse_park(0.0, limit, zero + POLE_PAIRS * theta))
    perfect = solve_point(bundle, xfemm, output / "perfect-current", math.degrees(theta), ideal)
    evidence = {
        "endpoints": probes,
        "native_mean_mnm": mean,
        "error": delta,
        "limits": CYCLE_LIMITS,
        "passed": all(v <= CYCLE_LIMITS[k] for k, v in delta.items()),
        "static_limit_iq_a": limit,
        "static_limit_torque_mnm": perfect["torque_nm"] * 1000,
        "same_state_check": True,
    }
    write_json(output / "audit.json", evidence)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "table", "bundle", "xfemm", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    check_cycle(args.run, args.table, args.bundle, args.xfemm, args.output)
