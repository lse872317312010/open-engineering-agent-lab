"""Select a causal brake-trim enable delay on two points and audit untouched points."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

FIT = ((0.28, 0.042), (5.28, 0.084))
CHECK = ((7.78, 0.063), (10.28, 0.042), (3.0, 0.075), (8.5, 0.050))
DELAYS = (0, 76, 80, 84, 88, 92)  # Zero identifies the feedback-off reference.
CONTROL = (
    "impulse_gain_a_per_nms",
    "impulse_enable_ms",
    "impulse_load_scale",
    "impulse_trim_limit_a",
)


TAIL_S = 0.09225
END_S = 0.096
TARGET_NM = -0.120


def tail_samples(path):
    """Read native dwell endpoints, interpolating only the two exact window edges."""
    with path.open() as f:
        prev = None
        for row in csv.DictReader(f):
            t, y = float(row["end_s"]), float(row["torque_nm"])
            if prev is not None:
                t0, y0 = prev
                if t <= t0:
                    raise ValueError("dwell timestamps must be strictly increasing")
                if t0 <= TAIL_S < t:
                    yield TAIL_S, y0 + (y - y0) * (TAIL_S - t0) / (t - t0)
                if TAIL_S < t < END_S:
                    yield t, y
                if t0 < END_S <= t:
                    yield END_S, y0 + (y - y0) * (END_S - t0) / (t - t0)
                    return
            prev = t, y
        if prev and abs(prev[0] - END_S) < 1e-12 and prev[0] < END_S:
            yield END_S, prev[1]


def tail_metrics(samples, expected_delta):
    """Integrate squared linear torque error, including the incomplete cogging period."""
    if len(samples) < 2 or samples[0][0] != TAIL_S or samples[-1][0] != END_S:
        raise ValueError("incomplete terminal dwell window")
    impulse = square = 0
    for (t0, y0), (t1, y1) in zip(samples[:-1], samples[1:], strict=True):
        dt = t1 - t0
        if dt <= 0 or not all(map(math.isfinite, (dt, y0, y1))):
            raise ValueError("invalid terminal dwell sample")
        a, b = 1000 * (y0 - TARGET_NM), 1000 * (y1 - TARGET_NM)
        impulse += dt * (a + b) / 2
        square += dt * (a * a + a * b + b * b) / 3
    if abs(impulse - expected_delta) > 1e-7:
        raise ValueError("terminal dwell integral differs from impulse trace")
    return math.sqrt(square / (END_S - TAIL_S))


def compare(reference, scores):
    error = abs(reference["final_error_mnms"])
    rms = reference["torque_tracking_rms_mnm"]
    if error <= 0 or rms <= 0:
        raise ValueError("relative metrics need positive reference errors")
    improvement = 100 * (1 - abs(scores["final_error_mnms"]) / error)
    growth = 100 * (scores["torque_tracking_rms_mnm"] / rms - 1)
    eligible = (
        growth <= 25 + 1e-10
        and scores["off_ms"] is None
        and scores["peak_v"] <= 16
        and scores["peak_phase_a"] <= 0.95
    )
    return dict(improvement_pct=improvement, torque_growth_pct=growth, eligible=eligible)


def select(rows):
    """Rank by worst improvement at the two fit points; fall back to off at a tie."""
    ranked = []
    for delay in DELAYS:
        pair = [rows[a, load, 1, delay] for a, load in FIT]
        if all(r["eligible"] for r in pair):
            ranked.append((min(r["improvement_pct"] for r in pair), delay == 0, delay))
    if not ranked:
        raise ValueError("no eligible timing in the training set")
    return max(ranked)[2]


def analyze(paths):
    protocols, points, rows, physical = {}, {}, {}, {}
    sources = {}
    for path in paths:
        d = json.loads(path.read_bytes())
        config = d["config"]
        a, load, sub = (
            round(config["initial_angle_deg"], 8),
            config["load_nm"],
            config["field_substeps"],
        )
        case_bytes = path.with_name("effective-protocol.json").read_bytes()
        case = json.loads(case_bytes)
        if hashlib.sha256(case_bytes).hexdigest() != config["protocol_sha256"]:
            raise ValueError("effective protocol hash mismatch")
        gain = case.get(CONTROL[0], 0)
        delay = case.get(CONTROL[1], 0)
        if (
            d["schema"] != "oeal.impulse-feedback.v1"
            or d["gain"] != gain
            or d["enable_ms"] != delay
            or gain not in (0, 65)
            or bool(gain) != bool(delay)
            or delay not in DELAYS
            or case.get(CONTROL[2], 1) != 1
            or d["load_scale"] != 1
            or (gain and (case.get(CONTROL[3]) != 0.0375 or d.get("trim_limit_a") != 0.0375))
        ):
            raise ValueError("unexpected controller settings")
        for name in CONTROL:
            case.pop(name, None)
        key = a, load, sub
        if case != protocols.setdefault(key, case):
            raise ValueError("different physical protocols in a timing comparison")
        shared = {
            k: v
            for k, v in config.items()
            if k not in ("initial_angle_deg", "load_nm", "protocol_sha256", "field_substeps")
        }
        if physical and shared != physical:
            raise ValueError("field table or protection settings differ across runs")
        physical = shared
        if (*key, delay) in points:
            raise ValueError("duplicate timing run")
        points[a, load, sub, delay] = d
        sources[a, load, sub, delay] = path
    for (a, load, sub, delay), d in points.items():
        ref = points[a, load, sub, 0]
        s = d["scores"]
        if not all(
            math.isfinite(s[k])
            for k in ("final_error_mnms", "torque_tracking_rms_mnm", "peak_v", "peak_phase_a")
        ):
            raise ValueError("nonfinite timing metric")
        t = d["signals"]["ms"]
        if t != ref["signals"]["ms"] or len(t) != 1921 or abs(t[-1] - 96) > 1e-8:
            raise ValueError("mismatched 96 ms comparison clocks")
        first = None
        if delay:
            ctl = d["control"]
            start = ctl["ms"][0]
            for ms, trim in zip(ctl["ms"], ctl["trim_a"], strict=True):
                if abs(trim) > 0.0375 + 1e-10 or (ms < start + delay - 1e-8 and abs(trim) > 1e-10):
                    raise ValueError("trim applied outside causal timer or current limit")
                if abs(trim) > 1e-10 and first is None:
                    first = ms
            if first is None:
                raise ValueError("enabled run has no applied trim")
            for channel in ("error_mnms", "speed"):
                if any(
                    abs(x - y) > 1e-9
                    for ms, x, y in zip(
                        t, d["signals"][channel], ref["signals"][channel], strict=True
                    )
                    if ms < first - 1e-8
                ):
                    raise ValueError("plant traces diverge before applied correction")
        source = sources[a, load, sub, delay]
        if source.with_name("tail.csv").exists():
            with source.with_name("tail.csv").open() as f:
                samples = [(float(r["end_s"]), float(r["torque_nm"])) for r in csv.DictReader(f)]
        else:
            samples = list(tail_samples(source.with_name("switching.csv")))
        index = round(TAIL_S / 0.00005)
        if abs(t[index] - TAIL_S * 1000) > 1e-8:
            raise ValueError("missing terminal window start on impulse clock")
        waveform = d["signals"]["error_mnms"]
        tail_rms = tail_metrics(samples, waveform[-1] - waveform[index])
        rows[a, load, sub, delay] = dict(
            angle=a,
            load=load,
            substeps=sub,
            delay_ms=delay,
            first_trim_ms=first,
            tail_torque_rms_mnm=tail_rms,
            **s,
            **compare(ref["scores"], s),
        )
    locked = select(rows)
    expected = {(a, load, 1, d) for a, load in FIT for d in DELAYS}
    expected.update((a, load, 1, d) for a, load in CHECK for d in {0, 76, locked})
    expected.update((a, load, 2, d) for a, load in (FIT[1], CHECK[2]) for d in {0, locked})
    if expected != set(rows):
        raise ValueError("incomplete or unexpected timing validation matrix")
    return dict(
        schema="oeal.brake-timing.v1", locked_ms=locked, rows=[rows[k] for k in sorted(rows)]
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports", type=Path, nargs="+")
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    args.output.write_text(json.dumps(analyze(args.reports), indent=2, allow_nan=False) + "\n")
