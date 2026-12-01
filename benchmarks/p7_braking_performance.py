"""Evaluate braking from the command edge over common time and full 15-degree pitch windows."""

import argparse
import json
from pathlib import Path

import numpy as np
from p7_bridge import sensed_ab
from p7_cogging_windows import windows
from p7_cycle_plant import CyclePlant
from p7_local_field_table import sha
from p7_mean_brake_replay import replay_mean
from p7_slotted_reversal_report import logged_sample
from p7_startup_review import csv_rows

from oeal.transforms import clarke, inverse_clarke, inverse_park


def check_gate_edge(cfg, commanded, observed, edge_current=None):
    """Reconstruct the sampled detector and its single-tick actuator latency."""
    if commanded != cfg.get("commanded_off_tick"):
        raise ValueError("commanded gate-off disagrees with effective protocol")
    samples = observed if edge_current is None else [*observed, edge_current]
    hit = next((i for i, amps in enumerate(samples) if amps >= cfg["threshold_a"]), None)
    expected = hit + 1 if hit is not None else None
    if commanded is not None:
        if expected is None or commanded < expected:
            expected, reason = commanded, "commanded"
        else:
            reason = "overcurrent"
        if cfg.get("gate_off_reason") != reason:
            raise ValueError("gate-off reason disagrees with control history")
    elif cfg["off_tick"] is None and expected == len(observed):
        # Older runs can end immediately after detection, before the switch edge is serviced.
        expected = None
    if hit != cfg["detect_tick"] or cfg["off_tick"] != expected:
        raise ValueError("phase overcurrent reconstruction disagrees with gate state")


def performance(directory, protocol, table):
    if (directory / "effective-protocol.json").exists():
        protocol = directory / "effective-protocol.json"
    cfg = json.loads((directory / "startup.json").read_bytes())
    case = json.loads(protocol.read_bytes())
    if cfg["protocol_sha256"] != sha(protocol) or cfg["table_sha256"] != sha(table):
        raise ValueError("protocol or field table identity mismatch")
    review = json.loads((directory / "review.json").read_bytes())
    if review["schema"] != "oeal.protection-frontend.v1" or review["config"] != cfg:
        raise ValueError("requires the matching audited protection-clock result")
    if "end_s" not in cfg:
        raise ValueError("use a common absolute stop time with --end-ms")
    ts = case["sample_period_s"]
    inertia, drag = case["rotor_inertia_kg_m2"], case["viscous_damping_nm_per_rad_s"]
    ref = csv_rows_reference(directory / "torque-reference.csv")
    target = ref[0][1]
    request_s = ref[0][0]
    pre = csv_rows(directory / "switching.csv")
    tail_file = directory / "freewheel.csv"
    rows = pre + (csv_rows(tail_file) if tail_file.exists() else [])
    t = np.r_[0.0, [row["end_s"] for row in rows]]
    dt = np.diff(t)
    if np.any(dt <= 0) or abs(t[-1] - cfg["end_s"]) > 1e-12:
        raise ValueError("incomplete time window")
    start = int(np.argmin(abs(t - request_s)))
    if abs(t[start] - request_s) > 1e-12:
        raise ValueError("braking command is not on a recorded boundary")
    angle = np.r_[case["initial_theta_mechanical_rad"], [v["theta_rad"] for v in rows]]
    speed = np.r_[case["initial_speed_rad_s"], [v["speed_rad_s"] for v in rows]]
    torque = np.r_[
        logged_sample(directory / "field-start").torque_nm, [v["torque_nm"] for v in rows]
    ]
    load = np.array([v["load_nm"] for v in rows])
    avg_speed = (speed[1:] + speed[:-1]) / 2
    avg_torque = (torque[1:] + torque[:-1]) / 2
    if max(abs(np.diff(angle) - dt * avg_speed)) > 1e-10:
        raise ValueError("angle integration does not match shaft speed")
    k = inertia * (speed**2 - speed[0] ** 2) / 2

    def integral(values):
        return np.r_[0, np.cumsum(dt * values)]

    work = integral(avg_torque * avg_speed)
    load_work = integral(load * avg_speed)
    friction = integral(drag * avg_speed**2)
    residual = max(abs(k - work + load_work + friction))
    if residual > 1e-6:
        raise ValueError(f"shaft work balance failed: {residual} J")
    plant = CyclePlant(table, json.loads(table.read_bytes())["electrical_zero_rad"])
    zero = [0.0, 0.0]
    cogging = np.array([plant.sample(zero, a).torque_nm for a in angle])
    relative = np.rad2deg(angle[start:] - angle[start])
    elapsed = t[start:]
    pitch = windows(relative, elapsed, torque[start:] * 1000, target * 1000, 15)
    no_load = windows(relative, elapsed, cogging[start:] * 1000, 0, 15)
    for cycle, baseline in zip(pitch, no_load, strict=True):
        cycle["zero_current_mnm"] = baseline["mean_mnm"]
        cycle["current_effect_mnm"] = cycle["mean_mnm"] - baseline["mean_mnm"]
        cycle["speed_change_rad_s"] = float(
            np.interp(cycle["end_ms"], t * 1000, speed)
            - np.interp(cycle["start_ms"], t * 1000, speed)
        )
    abc = np.vstack([np.zeros(3), [[v[f"i_{p}_a"] for p in "abc"] for v in rows]])
    copper = integral(
        np.array([v["resistance_ohm"] for v in rows])
        * np.sum(abc[:-1] ** 2 + abc[:-1] * abc[1:] + abc[1:] ** 2, axis=1)
        / 3
    )

    def column(key):
        return np.r_[0, [v[key] for v in rows]]

    returned = -column("bridge_j")
    sink = column("discharge_j")
    stored = column("capacitor_j")
    esr = column("esr_j")
    supply = column("source_j")
    line_loss = column("source_r_j")
    dc_error = max(abs(supply + returned - line_loss - stored - sink - esr))
    if dc_error > 1e-9:
        raise ValueError("DC energy audit failed")
    off_ms = None if cfg["off_tick"] is None else cfg["off_tick"] * ts * 1000
    last_current = np.flatnonzero(np.max(np.abs(abc), axis=1) > 1e-3)
    above = np.max(np.abs(abc), axis=1)
    metrics = dict(
        command_ms=request_s * 1000,
        target_mnm=target * 1000,
        off_ms=off_ms,
        start_speed=speed[0],
        request_speed=speed[start],
        end_speed=speed[-1],
        request_delta_speed=speed[-1] - speed[start],
        end_ms=t[-1] * 1000,
        last_above_1ma_ms=t[last_current[-1]] * 1000 if last_current.size else None,
        final_current_a=above[-1],
        peak_v=review["metrics"]["peak_v"],
        peak_phase_a=max(above),
        mean_torque_mnm=np.dot(dt[start:], avg_torque[start:]) * 1000 / (t[-1] - t[start]),
        shaft_balance_uj=residual * 1e6,
        dc_balance_uj=dc_error * 1e6,
    )
    energies = dict(
        kinetic=k,
        electromagnetic_work=work,
        load_work=load_work,
        viscous=friction,
        bridge_return=returned,
        capacitor=stored,
        discharge=sink,
        esr=esr,
        copper=copper,
        supply=supply,
        source_resistance=line_loss,
    )
    # Export curves on the control clock after integrating on every physical dwell.
    grid = np.arange(round(cfg["end_s"] / ts) + 1) * ts

    def sampled(a):
        return np.interp(grid, t, a).tolist()

    signals = dict(
        ms=(grid * 1000).tolist(),
        angle_deg=sampled(np.rad2deg(angle)),
        speed=sampled(speed),
        torque_mnm=sampled(torque * 1000),
        zero_mnm=sampled(cogging * 1000),
        phase_peak=sampled(above),
        bus_v=sampled(np.r_[cfg["source_v"], [v["bus_v"] for v in rows]]),
    )
    signals.update({key + "_mj": sampled(value * 1000) for key, value in energies.items()})
    controls = csv_rows(directory / "control.csv")
    if "brake_ramp_ms" in case:
        samples = np.genfromtxt(directory / "control.csv", delimiter=",", names=True, ndmin=1)
        expected = replay_mean(
            directory,
            table.with_name("cycle-envelope.json"),
            case,
            samples,
            envelope_sha256=cfg["envelope_sha256"],
        )
        iq_error = float(np.max(np.abs(expected - samples["iq_reference_a"])))
        if iq_error > 1e-10:
            raise ValueError("applied q-axis command disagrees with independent controller replay")
        metrics["iq_replay_max_error_a"] = iq_error
    sensor = csv_rows(directory / "sensor-angle.csv")
    observed = []
    for step, measured in zip(controls, sensor, strict=True):
        if step["start_s"] != measured["time_s"]:
            raise ValueError("control and protection clocks differ")
        ab = inverse_park(step["id_start_a"], step["iq_start_a"], measured["read_electrical_rad"])
        observed.append(float(max(map(abs, inverse_clarke(*ab)))))
    commanded = case.get("commanded_off_tick")
    # A gate-disable edge samples current but emits no further PI/control row.
    edge_current = None
    if commanded is not None and cfg["off_tick"] == commanded:
        offset = np.asarray(case["bridge"]["offset_abc_a"]) - case["bridge"].get("zero_abc_a", 0.0)
        endpoint = [pre[-1][f"i_{p}_a"] for p in "abc"]
        read_ab = sensed_ab(clarke(*endpoint)[:2], offset)
        edge_current = float(max(map(abs, inverse_clarke(*read_ab))))
    check_gate_edge(cfg, commanded, observed, edge_current)
    if commanded is not None:
        metrics.update(
            gate_off_reason=cfg["gate_off_reason"], commanded_off_ms=commanded * ts * 1000
        )
    command = dict(
        overcurrent_read_a=observed,
        ms=[v["start_s"] * 1000 for v in controls],
        iq_reference_a=[v["iq_reference_a"] for v in controls],
        iq_read_a=[v["iq_start_a"] for v in controls],
    )
    cfg_short = dict(
        ripple_amplitude_a=case["ripple_amplitude_a"],
        brake_ramp_ms=case.get("brake_ramp_ms", 0.0),
        initial_angle_deg=float(np.rad2deg(case["initial_theta_mechanical_rad"])),
        load_nm=case["load_schedule"][-1][1],
        phase_us=cfg["frontend"]["phase_us"],
        filter_us=cfg["frontend"]["filter_us"],
        esr_ohm=cfg["frontend"]["esr_ohm"],
        delay_ticks=cfg["chopper"]["delay_ticks"],
        field_substeps=cfg["field_substeps"],
        cap_uf=cfg["capacitance_uf"],
        threshold_a=cfg["threshold_a"],
        offset_v=cfg["chopper"]["offset_v"],
        chopper_ohm=cfg["chopper"]["ohm"],
        source_ohm=cfg["source_ohm"],
        protocol_sha256=cfg["protocol_sha256"],
        table_sha256=cfg["table_sha256"],
    )
    return dict(
        schema="oeal.braking-performance.v1",
        config=cfg_short,
        metrics=metrics,
        periods=pitch,
        energy_mj={key: value[-1] * 1000 for key, value in energies.items()},
        signals=signals,
        control=command,
    )


def csv_rows_reference(path):
    import csv

    with path.open() as stream:
        records = [
            (float(r["time_s"]), float(r["target_torque_nm"])) for r in csv.DictReader(stream)
        ]
    if not records or len({v for _, v in records}) != 1:
        raise ValueError("a constant braking request is required")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("directory", "protocol", "table"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    data = performance(args.directory, args.protocol, args.table)
    (args.directory / "braking.json").write_text(json.dumps(data, allow_nan=False) + "\n")
