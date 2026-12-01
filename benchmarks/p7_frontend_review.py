"""Reconstruct the protection clock, filter, terminal voltages and energy from solver CSVs."""

import json
import math
from pathlib import Path

from p7_startup_review import csv_rows
from scipy.special import exprel


def close(a, b, tol=1e-9):
    if not math.isclose(a, b, abs_tol=tol, rel_tol=1e-12):
        raise ValueError(f"protection audit mismatch: {a} versus {b}")


def review(directory, case, meta):
    pre = csv_rows(directory / "switching.csv")
    post = []
    if meta["off_tick"] is not None and not math.isclose(
        meta.get("end_s", -1), meta["off_tick"] * case["sample_period_s"], abs_tol=1e-13
    ):
        post = csv_rows(directory / "freewheel.csv")
    control = csv_rows(directory / "control.csv")
    front, ch = meta["frontend"], meta["chopper"]
    ts = case["sample_period_s"]
    cap = meta["capacitance_uf"] / 1e6
    esr, tau = front["esr_ohm"], front["filter_us"] / 1e6
    phase = front["phase_us"] / 1e6
    source = meta["source_v"]
    vc = terminal = filtered = source
    previous_abc = [0.0] * 3
    now = heat = energy = balance = peak_a = 0.0
    active, due = False, None
    samples, events = [], []
    trace = {
        key: []
        for key in (
            "ms",
            "start_v",
            "end_v",
            "cap_v",
            "filtered_v",
            "discharge_a",
            "discharge_mj",
            "esr_mj",
            "phase_peak_a",
            "torque_nm",
        )
    }
    peak = source
    cap_peak = source
    first_over = None
    last_control = -1
    for i, row in enumerate(pre + post):
        end, dt = row["end_s"], row["dwell_s"]
        close(end - now, dt, 1e-13)
        n = len(samples)
        aperture = phase + n * ts
        if abs(now - aperture) < 1e-13:
            read = filtered + ch["offset_v"]
            for value, logged in zip(
                (aperture, terminal, filtered, read), front["samples"][n], strict=True
            ):
                close(value, logged)
            samples.append([aperture * 1000, terminal, filtered, read])
            if active and read <= ch["off_v"]:
                active = False
                events.append([n, "off", terminal])
            elif not active:
                if due is None and read >= ch["on_v"]:
                    due = n + ch["delay_ticks"]
                    events.append([n, "detect", terminal])
                if due == n:
                    due, active = None, True
                    events.append([n, "on", terminal])
            aperture += ts
        if end > aperture + 1e-13 or bool(row["chopper_on"]) != active:
            raise ValueError("missed ADC or incorrect actuator state")
        if i < len(pre) and int(row["tick"]) != last_control:
            last_control = int(row["tick"])
            close(control[last_control]["bus_read_v"], terminal if meta["sampled"] else source)
        abc = [row[f"i_{p}_a"] for p in "abc"]
        mean = [(a + b) / 2 for a, b in zip(previous_abc, abc, strict=True)]
        if i < len(pre):
            high = [
                int(a < 0) if row[f"blank_{p}"] and a != 0 else row[f"gate_{p}"]
                for p, a in zip("abc", previous_abc, strict=True)
            ]
            bridge = sum(h * a for h, a in zip(high, mean, strict=True))
        else:
            bridge = sum(min(a, 0) + min(b, 0) for a, b in zip(previous_abc, abc, strict=True)) / 2
        previous_abc = abc
        close(bridge, row["bridge_a"])
        mid = row["mid_bus_v"]
        clamp = mid / ch["ohm"] if active else 0
        amps = max(0, (source - mid) / meta["source_ohm"]) - bridge - clamp
        start = vc + esr * amps
        vc += dt * amps / cap
        terminal = vc + esr * amps
        close((start + terminal) / 2, mid)
        close(row["bus_start_v"], start)
        close(row["cap_v"], vc)
        close(row["bus_v"], terminal)
        close(row["discharge_a"], clamp)
        if tau:
            x = -dt / tau
            filtered = (
                math.exp(x) * filtered
                - math.expm1(x) * start
                + (1 - exprel(x)) * (terminal - start)
            )
        else:
            filtered = terminal
        close(filtered, row["filtered_v"])
        heat += dt * esr * amps**2
        energy += dt * mid * clamp
        close(heat, row["esr_j"], 1e-12)
        close(energy, row["discharge_j"], 1e-12)
        gap = (
            row["source_j"]
            - row["source_r_j"]
            - row["bridge_j"]
            - heat
            - energy
            - cap * (vc**2 - source**2) / 2
        )
        balance = max(balance, abs(gap))
        close(gap, 0, 1e-10)
        peak = max(peak, start, terminal)
        cap_peak = max(cap_peak, vc)
        if first_over is None:
            if start > 16:
                first_over = now * 1000
            elif terminal > 16:
                first_over = end * 1000
        phase_a = max(map(abs, abc))
        peak_a = max(peak_a, phase_a)
        for seq, value in zip(
            trace.values(),
            (
                end * 1000,
                start,
                terminal,
                vc,
                filtered,
                clamp,
                energy * 1000,
                heat * 1000,
                phase_a,
                row["torque_nm"],
            ),
            strict=True,
        ):
            seq.append(value)
        now = end
    if len(samples) != len(front["samples"]) or len(events) != len(ch["events"]):
        raise ValueError("incorrect protection log length")
    for (n, kind, v), event in zip(events, ch["events"], strict=True):
        if (n, kind) != tuple(event[:2]):
            raise ValueError("incorrect protection event")
        close(v, event[2])
    metrics = dict(
        peak_v=peak,
        cap_peak_v=cap_peak,
        over_ms=first_over,
        margin_v=16 - peak,
        peak_phase_a=peak_a,
        discharge_mj=energy * 1000,
        esr_mj=heat * 1000,
        end_ms=now * 1000,
        off_ms=meta["off_tick"] * ts * 1000 if meta["off_tick"] is not None else None,
        max_balance_j=balance,
    )
    return dict(
        schema="oeal.protection-frontend.v1",
        config=meta,
        metrics=metrics,
        signals=trace,
        samples=samples,
    )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("protocol", type=Path)
    args = p.parse_args()
    from p7_local_field_table import sha

    config = json.loads((args.directory / "startup.json").read_bytes())
    if sha(args.protocol) != config["protocol_sha256"]:
        p.error("protocol digest mismatch")
    audit = review(args.directory, json.loads(args.protocol.read_bytes()), config)
    (args.directory / "review.json").write_text(json.dumps(audit, allow_nan=False) + "\n")
