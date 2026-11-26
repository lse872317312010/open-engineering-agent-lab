"""Export a portable full-rate trace and braking criteria from a cycle-wide drive result."""

import argparse
import json
from pathlib import Path

import numpy as np
from p7_cogging_windows import review


def summarize(path):
    result = json.loads(path.read_text())
    info = review(path)
    windows = info["windows"]
    rows = result["rows"]
    signals = result["signals"]
    dwell, control, thermal = (signals[k] for k in ("dwell", "control", "thermal"))
    ticks = np.asarray(dwell["tick"], dtype=int)
    currents = np.max(np.abs([dwell[f"i_{p}_a"] for p in "abc"]), axis=0)
    phase_peaks = np.zeros(len(rows))
    np.maximum.at(phase_peaks, ticks, currents)
    target = info["target_mnm"]
    errors = np.asarray([w["mean_mnm"] - target for w in windows])
    worst_last = float(max(abs(errors[-3:]))) if len(errors) >= 3 else None
    updates = result.get("mean_updates", [])
    by_edge = {u["end_deg"]: u for u in updates}
    for w in windows:
        event = by_edge.get(w["end_deg"])
        w["observer_mnm"] = 1000 * event["estimated_mean_nm"] if event else None
        w["next_iq_a"] = event["iq_reference_a"] if event else None
    trace = {
        k: [round(float(r[k]), digits) for r in rows]
        for k, digits in (
            ("end_ms", 6),
            ("mean_mnm", 3),
            ("iq_ref_a", 6),
            ("iq_a", 6),
            ("speed_rad_s", 6),
            ("angle_deg", 6),
        )
    }
    trace["phase_peak_a"] = np.round(phase_peaks, 6).tolist()
    for k in ("vq_command_v", "duty_a", "duty_b", "duty_c"):
        trace[k] = np.round(control[k], 6).tolist()
    temp = {k: thermal[k] for k in ("time_s", "temp_a_c", "temp_b_c", "temp_c_c")}
    return {
        **info,
        "schema": "oeal.mean-brake-review.v1",
        "trace": trace,
        "thermal": temp,
        "peak_a": float(max(phase_peaks)),
        "exceed_ticks": int(sum(phase_peaks > 1)),
        "rms_window_error_mnm": float(np.sqrt(np.mean(errors**2))),
        "last_three_error_mnm": worst_last,
        "pass": worst_last is not None and worst_last <= 12 and float(max(phase_peaks)) <= 1.0,
        "native_checks": result["native_checks"],
        "mesh_delta_mnm": result["mesh_torque_delta_mnm"],
        "updates": len(updates),
        "observer_clips": sum(int(r["clipped_sample"]) for r in result.get("mean_observer", [])),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(summarize(args.result), allow_nan=False) + "\n")
