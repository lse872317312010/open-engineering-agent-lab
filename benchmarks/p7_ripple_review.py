"""Compare braking ripple at matched mechanical sectors, preserving the full-rate amplitude test."""

import argparse
import json
from pathlib import Path

import numpy as np
from p7_mean_brake_report import summarize


def without_amplitude(config):
    return {k: v for k, v in config.items() if k != "ripple_amplitude_a"}


def compare(candidate, baseline):
    if candidate["request"].get("allocator") != "period-mean":
        raise ValueError("ripple review requires the period-mean allocator")
    if without_amplitude(candidate["request"]) != without_amplitude(baseline["request"]):
        raise ValueError("compensation trials must match all other request fields")
    if baseline["request"].get("ripple_amplitude_a", 0) != 0:
        raise ValueError("baseline must have zero injected current")
    by_angle = {(w["start_deg"], w["end_deg"]): w for w in baseline["windows"]}
    for w in candidate["windows"]:
        other = by_angle.get((w["start_deg"], w["end_deg"]))
        ref = other["peak_to_peak_mnm"] if other else 0
        w["reduction_pct"] = 100 * (ref - w["peak_to_peak_mnm"]) / ref if ref > 0 else None
        error = w["mean_mnm"] - candidate["target_mnm"]
        w["ripple_rms_mnm"] = max(0.0, w["instant_error_rms_mnm"] ** 2 - error**2) ** 0.5
    gains = [w["reduction_pct"] for w in candidate["windows"][-3:]]
    lowest = min(gains) if len(gains) == 3 and None not in gains else None
    candidate.update(
        baseline_sha256=baseline["result_sha256"],
        worst_reduction_pct=lowest,
        ripple_pass=candidate["pass"] and lowest is not None and lowest >= 10.0,
    )


def assess(path, baseline):
    report = summarize(path)
    ref = report if path.resolve() == baseline.resolve() else summarize(baseline)
    compare(report, ref)
    result = json.loads(path.read_text())
    if path.resolve() != baseline.resolve():
        other = json.loads(baseline.read_text())
        identity = ("schema", "backend", "transient_field", "table_sha256", "cycle_envelope_sha256")
        if any(result[key] != other[key] for key in identity) or (
            without_amplitude(result["config"]) != without_amplitude(other["config"])
        ):
            raise ValueError("both results must use identical plant, field tables and settings")
    report["copper_mj"] = 1000 * sum(result["signals"]["thermal"]["copper_j"])
    report["model_sha256"] = result["table_sha256"]
    signals = result["signals"]["dwell"]
    a = np.rad2deg(signals["theta_rad"])
    tq = 1000 * np.asarray(signals["torque_nm"])
    for w in report["windows"]:
        axis = np.linspace(w["start_deg"], w["end_deg"], 301)
        w["profile_mnm"] = np.round(np.interp(axis, a, tq), 3).tolist()
    trace = report["trace"]
    trace["iq_base_a"] = trace["iq_ref_a"].copy()
    trace["injection_a"] = [0.0] * len(trace["end_ms"])
    for row in result["mean_observer"]:
        tick = int(row["tick"])
        trace["iq_base_a"][tick] = round(row.get("iq_base_a", row["iq_reference_a"]), 6)
        trace["injection_a"][tick] = round(row.get("injection_a", 0.0), 6)
    report["schema"] = "oeal.ripple-review.v1"
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("candidate", "baseline", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(assess(args.candidate, args.baseline), allow_nan=False) + "\n"
    )
