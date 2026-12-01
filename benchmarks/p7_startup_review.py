"""Audit charge, sampled feedback and event times and generate a portable trajectory review."""

import csv
import json
import math
from pathlib import Path

import numpy as np
from p7_slotted_reversal_report import logged_sample


def csv_rows(file):
    with file.open() as stream:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(stream)]


def audit_chopper(rows, ts, source_v, config):
    """Reconstruct switching decisions independently from recorded bus boundaries."""
    pending = None
    active = False
    samples = {"ms": [], "actual_v": [], "measured_v": []}
    next_sample = 0
    events = []
    start = 0.0
    voltage = source_v
    for row in rows:
        if abs(start - next_sample * ts) < 1e-12:
            measured = voltage + config.get("offset_v", 0)
            samples["ms"].append(next_sample * ts * 1000)
            samples["actual_v"].append(voltage)
            samples["measured_v"].append(measured)
            if active and measured <= config["off_v"]:
                active = False
                events.append((next_sample, "off", voltage))
            elif not active:
                if pending is None and measured >= config["on_v"]:
                    events.append((next_sample, "detect", voltage))
                    pending = next_sample + config["delay_ticks"]
                if pending == next_sample:
                    pending = None
                    active = True
                    events.append((next_sample, "on", voltage))
            next_sample += 1
        if row["chopper_on"] != int(active) or row["end_s"] > next_sample * ts + 1e-12:
            raise ValueError("discharge logic or sample clock differs from physical trace")
        voltage, start = row["bus_v"], row["end_s"]
    if events != [tuple(e) for e in config["events"]]:
        raise ValueError("overvoltage event log differs from independent reconstruction")
    return samples


def review(folder, case, meta):
    ts = case["sample_period_s"]
    pre = csv_rows(folder / "switching.csv")
    post = csv_rows(folder / "freewheel.csv") if meta["off_tick"] is not None else []
    ctrl = csv_rows(folder / "control.csv")
    sensor = csv_rows(folder / "sensor-angle.csv")
    assert len(ctrl) == len(sensor)
    first = logged_sample(folder / "field-start")
    trace = {
        k: []
        for k in [
            "ms",
            "v",
            "a",
            "b",
            "c",
            "speed",
            "torque",
            "bridge",
            "source",
            "sink",
            "source_j",
            "source_r_j",
            "bridge_j",
            "sink_j",
            "sink_r_j",
            "capacitor_j",
        ]
    }
    discharge_a, discharge_j, chopper_on = [0.0], [0.0], [0]
    protection = {}
    if "chopper" in meta:
        protection["protection_samples"] = audit_chopper(
            pre + post, ts, case["dc_bus_v"], meta["chopper"]
        )
    torque = first.torque_nm
    sv = case["dc_bus_v"]
    v = sv
    last = 0
    trace_row = [0, v, 0, 0, 0, case["initial_speed_rad_s"], torque, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    for seq, val in zip(trace.values(), trace_row, strict=True):
        seq.append(val)
    cross_v = cross_i = None
    first_ms_torque = post_torque = 0
    clock = []
    read = []
    feedback = []
    duty = [[], [], []]
    tick = 0
    detected = None
    max_balance = 0
    for j, row in enumerate(pre + post):
        dt = row["dwell_s"]
        end = row["end_s"]
        mid = row["mid_bus_v"]
        ibus = row["bridge_a"]
        if not math.isclose(end - last, dt, abs_tol=1e-13):
            raise ValueError("broken dwell clock")
        if j < len(pre) and int(row["tick"]) == tick:
            ct = ctrl[tick]
            ss = sensor[tick]
            angle = ss["read_electrical_rad"]
            assert ss["id_read_a"] == ct["id_start_a"] and ss["iq_read_a"] == ct["iq_start_a"]
            alpha = ss["id_read_a"] * math.cos(angle) - ss["iq_read_a"] * math.sin(angle)
            beta = ss["id_read_a"] * math.sin(angle) + ss["iq_read_a"] * math.cos(angle)
            sensed = max(
                abs(alpha),
                abs(-alpha / 2 + math.sqrt(3) * beta / 2),
                abs(-alpha / 2 - math.sqrt(3) * beta / 2),
            )
            if detected is None and sensed >= meta["threshold_a"]:
                detected = tick
            if abs(ct["bus_read_v"] - (v if meta["sampled"] else sv)) > 1e-9:
                raise ValueError("sample and actual bus boundary differ")
            clock.append(ct["start_s"] * 1000)
            read.append(ct["bus_read_v"])
            feedback.append(sensed)
            for seq, p in zip(duty, "abc", strict=True):
                seq.append(ct["duty_" + p])
            tick += 1
        abc = [row[f"i_{p}_a"] for p in "abc"]
        if abs(sum(abc)) > 1e-9 or abs((v + row["bus_v"]) / 2 - mid) > 1e-9:
            raise ValueError("inconsistent bridge state")
        if meta["source_ohm"] is not None:
            source = max(0, (sv - mid) / meta["source_ohm"])
            sink = max(0, (mid - 12) / 2) if meta["sink"] else 0
            cap = meta["capacitance_uf"] * 1e-6
            diverted = row.get("discharge_a", 0)
            if "chopper" in meta:
                conf = meta["chopper"]
                amps = mid / conf["ohm"] if row["chopper_on"] else 0
                if (
                    abs(amps - diverted) > 1e-10
                    or abs(discharge_j[-1] + dt * amps**2 * conf["ohm"] - row["discharge_j"])
                    > 1e-12
                ):
                    raise ValueError("resistor pulse audit failed")
                discharge_a.append(diverted)
                discharge_j.append(row["discharge_j"])
                chopper_on.append(int(row["chopper_on"]))
            if abs(cap * (row["bus_v"] - v) - dt * (source - ibus - sink - diverted)) > 1e-12:
                raise ValueError("capacitor charge does not close")
        if j < len(pre):
            previous = np.array([trace[p][-1] for p in "abc"])
            gates = np.array([row[f"gate_{p}"] for p in "abc"])
            blank = [row[f"blank_{p}"] for p in "abc"]
            high = np.where(blank, np.where(previous == 0, gates, previous < 0), gates)
            expected = float(high @ ((previous + abc) / 2))
        else:
            previous = np.array([trace[p][-1] for p in "abc"])
            expected = float((np.minimum(previous, 0).sum() + np.minimum(abc, 0).sum()) / 2)
        if not math.isclose(expected, ibus, abs_tol=1e-10):
            raise ValueError("bridge current mismatch")
        v = row["bus_v"]
        if v > 16 and cross_v is None:
            cross_v = end * 1000
        if max(map(abs, abc)) > 1 and cross_i is None:
            cross_i = end * 1000
        # Integrate only the common first millisecond for comparisons with different stop times.
        duration = max(0, min(end, 0.001) - last)
        if duration > 0:
            first_ms_torque += duration * (
                torque + (row["torque_nm"] - torque) * duration / (2 * dt)
            )
        if j >= len(pre):
            post_torque += dt * (torque + row["torque_nm"]) / 2
        torque = row["torque_nm"]
        last = end
        ledger = [row[k] for k in list(trace)[10:]]
        balance = ledger[0] - sum(ledger[1:]) - discharge_j[-1]
        max_balance = max(max_balance, abs(balance))
        if abs(balance - row["balance_j"]) > 1e-12 or max_balance > 1e-10:
            raise ValueError("energy balance")
        for seq, val in zip(
            trace.values(),
            [
                end * 1000,
                v,
                *abc,
                row["speed_rad_s"],
                torque,
                ibus,
                row["source_a"],
                row["sink_a"],
                *ledger,
            ],
            strict=True,
        ):
            seq.append(val)
    if tick != len(ctrl) or detected != meta["detect_tick"]:
        raise ValueError("sampled trip audit failed")
    if meta["off_tick"] is not None and meta["off_tick"] != detected + 1:
        raise ValueError("wrong delay")
    split = len(pre) + 1
    metrics = dict(
        peak_v=max(trace["v"]),
        pre_peak_v=max(trace["v"][:split]),
        min_v=min(trace["v"]),
        peak_a=max(abs(x) for p in "abc" for x in trace[p]),
        over_v_ms=cross_v,
        over_i_ms=cross_i,
        off_ms=meta["off_tick"] * ts * 1000 if post else None,
        detect_ms=detected * ts * 1000 if detected is not None else None,
        end_ms=last * 1000,
        first_ms_torque=first_ms_torque / 0.001 if last >= 0.001 - 1e-12 else None,
        tail_torque=post_torque / 0.002 if post else None,
        max_balance_j=max_balance,
    )
    if "chopper" in meta:
        trace.update(discharge_a=discharge_a, discharge_j=discharge_j, chopper_on=chopper_on)
        metrics.update(
            discharge_j=discharge_j[-1],
            peak_discharge_a=max(discharge_a),
            peak_resistor_w=max(discharge_a) ** 2 * meta["chopper"]["ohm"],
        )
    return dict(
        **protection,
        schema="oeal.startup-review.v1",
        config=meta,
        metrics=metrics,
        signals=trace,
        sampled=dict(
            ms=clock, bus=read, amps=feedback, duty_a=duty[0], duty_b=duty[1], duty_c=duty[2]
        ),
    )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("protocol", type=Path)
    args = p.parse_args()
    from p7_local_field_table import sha

    meta = json.loads((args.folder / "startup.json").read_bytes())
    if sha(args.protocol) != meta["protocol_sha256"]:
        raise ValueError("protocol hash mismatch")
    if "frontend" in meta:
        from p7_frontend_review import review as audit
    else:
        audit = review
    data = audit(args.folder, json.loads(args.protocol.read_bytes()), meta)
    (args.folder / "review.json").write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n"
    )
