"""Resolve braking impulse, complete pitch windows and observer updates on their own clocks."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from p7_cycle_plant import CyclePlant
from p7_local_field_table import sha


def trace(path, fields):
    with path.open() as stream:
        rows = [[float(row[k]) for k in fields] for row in csv.DictReader(stream)]
    return np.array(rows).reshape(-1, len(fields)).T


class DwellIntegral:
    """Integral of a piecewise-linear dwell signal, with exact partial-edge evaluation."""

    def __init__(self, time, signal):
        self.t, self.y = np.asarray(time), np.asarray(signal)
        dt = np.diff(self.t)
        if len(dt) < 1 or np.any(dt <= 0) or not np.isfinite([self.t, self.y]).all():
            raise ValueError("need finite values and strictly increasing dwell times")
        self.total = np.r_[0, np.cumsum(dt * (self.y[:-1] + self.y[1:]) / 2)]

    def at(self, t):
        if np.any(np.asarray(t) < self.t[0] - 1e-12) or np.any(np.asarray(t) > self.t[-1] + 1e-12):
            raise ValueError("integration endpoint outside the dwell trace")
        t = np.clip(t, self.t[0], self.t[-1])
        i = np.clip(np.searchsorted(self.t, t) - 1, 0, len(self.t) - 2)
        return self.total[i] + (t - self.t[i]) * (self.y[i] + np.interp(t, self.t, self.y)) / 2


def review(root, table):
    perf = json.loads((root / "braking.json").read_bytes())
    protocol = root / "effective-protocol.json"
    case = json.loads(protocol.read_bytes())
    config = perf["config"]
    if sha(protocol) != config["protocol_sha256"]:
        raise ValueError("effective protocol differs from the braking audit")
    m, s = perf["metrics"], perf["signals"]
    command = m["command_ms"] / 1000
    target = m["target_mnm"]
    fields = ("end_s", "torque_nm", "speed_rad_s", "load_nm", "theta_rad")
    dwell = trace(root / "switching.csv", fields)
    if (root / "freewheel.csv").exists():
        dwell = np.concatenate([dwell, trace(root / "freewheel.csv", fields)], axis=1)
    end, torque, speed, load, angle = dwell
    t = np.r_[0, end]
    w = np.r_[m["start_speed"], speed]
    if sha(table) != config["table_sha256"]:
        raise ValueError("field table differs from the braking audit")
    plant = CyclePlant(table, json.loads(table.read_text())["electrical_zero_rad"])
    theta = np.r_[case["initial_theta_mechanical_rad"], angle]
    zero = DwellIntegral(t, [1000 * plant.sample([0.0, 0.0], a).torque_nm for a in theta])
    angle = np.rad2deg(theta)
    electromagnetic = DwellIntegral(t, np.r_[s["torque_mnm"][0], torque * 1000])
    friction = DwellIntegral(t, 1000 * case["viscous_damping_nm_per_rad_s"] * w)
    # Load is constant within each dwell, including the dwell following a load step.
    load_total = np.r_[0, np.cumsum(np.diff(t) * load * 1000)]
    inertia = case["rotor_inertia_kg_m2"]
    w0 = np.interp(command, t, w)
    q0 = electromagnetic.at(command)
    d0 = friction.at(command)
    l0 = np.interp(command, t, load_total)
    if abs(1000 * t[-1] - m["end_ms"]) > 1e-7 or abs(speed[-1] - m["end_speed"]) > 1e-9:
        raise ValueError("dwell history disagrees with braking report")
    windows = []
    checkpoints = sorted({v for v in (32, 64) if v < m["end_ms"] - 1e-7} | {round(m["end_ms"], 8)})
    for ms in checkpoints:
        stop = ms / 1000
        if stop <= command:
            continue
        full = [p for p in perf["periods"] if p["end_ms"] <= ms + 1e-8]
        split = full[-1]["end_ms"] / 1000 if full else command
        q = electromagnetic.at(stop) - q0
        ideal = target * (stop - command)
        shaft_speed = np.interp(stop, t, w)
        momentum = 1000 * inertia * (shaft_speed - w0)
        resist = np.interp(stop, t, load_total) - l0
        drag = friction.at(stop) - d0
        residual = q - resist - drag - momentum
        if abs(residual) > 0.001:
            raise ValueError("angular momentum residual exceeds 0.001 mN m s")
        whole = sum((p["end_ms"] - p["start_ms"]) / 1000 * p["mean_mnm"] for p in full)
        tail = electromagnetic.at(stop) - electromagnetic.at(split)
        tail_zero = zero.at(stop) - zero.at(split)
        if abs(q - whole - tail) > 1e-7:
            raise ValueError("complete and partial pitches do not recover the total impulse")
        complete_error = whole - target * (split - command)
        windows.append(
            dict(
                end_ms=ms,
                end_speed=shaft_speed,
                delta_speed=shaft_speed - w0,
                angle_since_command_deg=np.interp(stop, t, angle) - np.interp(command, t, angle),
                mean_mnm=q / (stop - command),
                actual_mnms=q,
                request_mnms=ideal,
                error_mnms=q - ideal,
                complete_error_mnms=complete_error,
                partial_error_mnms=q - ideal - complete_error,
                complete=len(full),
                partial_ms=(stop - split) * 1000,
                partial_zero_mnms=tail_zero,
                partial_current_mnms=tail - tail_zero,
                partial_request_mnms=target * (stop - split),
                load_mnms=resist,
                drag_mnms=drag,
                momentum_mnms=momentum,
                residual_mnms=residual,
            )
        )
    updates = []
    event_path = root / "mean-update.csv"
    if event_path.exists():
        obs = trace(root / "mean-command.csv", ("tick", "angle_deg"))
        ts = case["sample_period_s"]
        # Replay uses the first sample on an encoder plateau. This experiment is forward-only.
        if np.any(np.diff(obs[1]) < 0):
            raise ValueError("observer update audit requires forward encoder motion")
        for deg, stop, estimate, q in trace(
            event_path, ("end_deg", "crossing_s", "estimated_mean_nm", "iq_reference_a")
        ).T:
            first = np.searchsorted(obs[1], deg - 15)
            if first >= len(obs[1]) or (first == 0 and obs[1, 0] != deg - 15):
                raise ValueError("missing observer interval start")
            j = max(0, first - 1)
            start = np.interp(deg - 15, obs[1, j : first + 1], obs[0, j : first + 1]) * ts
            actual = (electromagnetic.at(stop) - electromagnetic.at(start)) / (stop - start)
            updates.append(
                dict(
                    end_deg=deg,
                    start_ms=start * 1000,
                    end_ms=stop * 1000,
                    estimated_mnm=estimate * 1000,
                    actual_mnm=actual,
                    estimate_error_mnm=estimate * 1000 - actual,
                    next_iq_a=q,
                    **(
                        {
                            "raw_estimated_mnm": (
                                estimate + case["mean_bias"]["bias_nm"][int(deg / 15) % 6]
                            )
                            * 1000
                        }
                        if "mean_bias" in case
                        else {}
                    ),
                )
            )
    grid = np.array(s["ms"])
    active = np.maximum(grid / 1000, command)
    return dict(
        schema="oeal.brake-horizon.v1",
        config=dict(**config, gain=case["mean_feedback_gain"]),
        **({"calibration": case["mean_bias"]} if "mean_bias" in case else {}),
        metrics=m,
        checkpoints=windows,
        periods=perf["periods"],
        updates=updates,
        signals=dict(
            ms=s["ms"],
            impulse_mnms=(electromagnetic.at(active) - q0).tolist(),
            speed=s["speed"],
            torque_mnm=s["torque_mnm"],
            bus_v=s["bus_v"],
        ),
        control=perf["control"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("table", type=Path)
    args = parser.parse_args()
    directory = args.directory
    result = review(directory, args.table)
    (directory / "horizon.json").write_text(json.dumps(result, allow_nan=False) + "\n")
