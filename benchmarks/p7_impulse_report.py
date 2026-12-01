"""Audit shaft-impulse feedback against dwell-integrated electromagnetic torque."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from p7_local_field_table import sha


def analyze(root):
    history = root / "horizon.json"
    result = json.loads(history.read_bytes())
    protocol = root / "effective-protocol.json"
    case = json.loads(protocol.read_bytes())
    if (
        result["config"]["protocol_sha256"] != sha(protocol)
        or abs(result["metrics"]["end_ms"] - 96) > 1e-7
        or "calibration" not in result
    ):
        raise ValueError("requires the paired 96 ms phase-calibrated SPMSM protocol")
    metric = result["metrics"]
    signals = result["signals"]
    times = np.array(signals["ms"])
    command = metric["command_ms"]
    actual = np.array(signals["impulse_mnms"])
    request = metric["target_mnm"] * np.maximum(0, times - command) / 1000
    err = actual - request
    selected = times >= command - 1e-9
    J = case["rotor_inertia_kg_m2"]
    windows = []
    for row in result["checkpoints"]:
        i = np.argmin(abs(times - row["end_ms"]))
        if abs(err[i] - row["error_mnms"]) > 1e-7:
            raise ValueError("waveform and dwell impulse checkpoint disagree")
        windows.append(
            dict(
                end_ms=row["end_ms"],
                impulse_error_mnms=float(err[i]),
                speed=row["end_speed"],
                equivalent_target_speed=row["end_speed"] - err[i] / (1000 * J),
            )
        )
    scores = dict(
        final_error_mnms=float(err[-1]),
        waveform_rms_mnms=float(np.sqrt(np.mean(err[selected] ** 2))),
        torque_tracking_rms_mnm=float(
            np.sqrt(
                np.mean([(p["mean_mnm"] - metric["target_mnm"]) ** 2 for p in result["periods"]])
            )
        ),
        peak_phase_a=metric["peak_phase_a"],
        peak_v=metric["peak_v"],
        final_speed=metric["end_speed"],
        off_ms=metric["off_ms"],
    )
    gain = case.get("impulse_gain_a_per_nms", 0)
    delay = case.get("impulse_enable_ms", 0)
    scope = dict(ms=times.tolist(), error_mnms=err.tolist(), speed=signals["speed"])
    control = None
    if gain:
        with (root / "impulse-control.csv").open() as f:
            rows = list(csv.DictReader(f))
        ticks = np.array([int(r["tick"]) for r in rows])
        ctl_times = times[ticks]
        if not np.allclose(ctl_times, [float(r["time_s"]) * 1000 for r in rows], atol=1e-8, rtol=0):
            raise ValueError("control and electromagnetic clocks do not align")
        estimated = np.array([float(r["impulse_est_nms"]) * 1000 for r in rows])
        requested = np.array([float(r["trim_requested_a"]) for r in rows])
        trim = np.array([float(r["trim_applied_a"]) for r in rows])
        enabled = (ticks - ticks[0]) * case["sample_period_s"] >= delay / 1000
        cap = case.get("impulse_trim_limit_a", 0.20)
        if np.max(abs(trim)) > cap + 1e-9 or np.any(abs(trim[~enabled]) > 1e-10):
            raise ValueError("applied current exceeds scheduled trim authority")
        scores.update(
            estimator_rms_mnms=float(np.sqrt(np.mean((estimated - actual[ticks]) ** 2))),
            peak_trim_a=float(np.max(abs(trim))),
            clamp_ticks=int(np.sum(enabled & (abs(requested) > cap))),
            enabled_ticks=int(np.sum(enabled)),
        )
        control = dict(
            ms=ctl_times.tolist(),
            estimated_error_mnms=(estimated - request[ticks]).tolist(),
            trim_a=trim.tolist(),
            base_a=[float(r["base_a"]) for r in rows],
            command_a=[float(r["command_a"]) for r in rows],
        )
    return dict(
        schema="oeal.impulse-feedback.v1",
        gain=gain,
        enable_ms=delay,
        load_scale=case.get("impulse_load_scale", 1),
        **(
            {"trim_limit_a": case["impulse_trim_limit_a"]} if "impulse_trim_limit_a" in case else {}
        ),
        config=result["config"],
        horizon_sha256=sha(history),
        scores=scores,
        windows=windows,
        signals=scope,
        control=control,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    r = p.parse_args().directory
    (r / "impulse.json").write_text(json.dumps(analyze(r), allow_nan=False) + "\n")
