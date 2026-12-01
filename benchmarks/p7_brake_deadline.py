"""Verify an 88 ms native stop with a 3.75 ms terminal correction window."""

import argparse
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path

from p7_brake_duration import COMMAND_MS, DT_MS, POINTS, TAIL_MS, TARGET_MNM, read_dwell, trailing

STOP_MS = 88.0
DELAY_MS = STOP_MS - TAIL_MS - COMMAND_MS
TRIM = {
    "impulse_enable_ms": DELAY_MS,
    "impulse_trim_limit_a": 0.0375,
    "impulse_gain_a_per_nms": 65,
    "impulse_load_scale": 1,
}


def read(path):
    return json.loads(path.read_bytes())


def read_case(folder, config):
    path = folder / "effective-protocol.json"
    if hashlib.sha256(path.read_bytes()).hexdigest() != config["protocol_sha256"]:
        raise ValueError("protocol hash mismatch")
    return read(path)


def require_close(a, b, label, tol=1e-7):
    if not all(map(math.isfinite, (a, b))) or abs(a - b) > tol:
        raise ValueError(f"{label} mismatch")


def inspect(folder, baseline, off):
    horizon = read(folder / "horizon.json")
    ref = read(baseline / "impulse.json")
    config, m = horizon["config"], horizon["metrics"]
    shared = set(ref["config"]) | set(config)
    if any(config[k] != ref["config"][k] for k in shared - {"protocol_sha256"}):
        raise ValueError("plant or inverter differs between native experiment and feedback-off")
    case = read_case(folder, config)
    if any(case.pop(k, None) != v for k, v in TRIM.items()):
        raise ValueError("unexpected trim configuration")
    if case != read_case(baseline, ref["config"]) or ref["gain"] != 0:
        raise ValueError("feedback-off physical protocol differs")
    require_close(m["end_ms"], STOP_MS, "native stop")
    require_close(m["command_ms"], COMMAND_MS, "command")
    require_close(m["target_mnm"], TARGET_MNM, "target torque")
    if m["off_ms"] is not None:
        raise ValueError("unexpected bridge protection trip")

    compact_trim = folder / "trim.csv.gz"
    with (
        gzip.open(compact_trim, "rt")
        if compact_trim.exists()
        else (folder / "impulse-control.csv").open()
    ) as stream:
        trim = [
            (1000 * float(r["time_s"]), float(r["trim_applied_a"])) for r in csv.DictReader(stream)
        ]
    n = round((STOP_MS - COMMAND_MS) / DT_MS)
    if len(trim) != n:
        raise ValueError("wrong control sample count")
    first = None
    for i, (ms, amp) in enumerate(trim):
        require_close(ms, COMMAND_MS + i * DT_MS, "control clock")
        if not math.isfinite(amp) or abs(amp) > TRIM["impulse_trim_limit_a"] + 1e-10:
            raise ValueError("invalid applied trim")
        if abs(amp) > 1e-10 and first is None:
            first = ms
    if first is None:
        raise ValueError("trim never enabled")
    require_close(first, STOP_MS - TAIL_MS, "first applied trim")

    sig = horizon["signals"]
    if len(sig["ms"]) != round(STOP_MS / DT_MS) + 1:
        raise ValueError("unexpected native horizon clock")
    for i, (ms, actual, speed) in enumerate(
        zip(sig["ms"], sig["impulse_mnms"], sig["speed"], strict=True)
    ):
        require_close(ms, i * DT_MS, "native sample clock")
        if ms < first:
            requested = TARGET_MNM * max(ms - COMMAND_MS, 0) / 1000
            require_close(actual - requested, ref["signals"]["error_mnms"][i], "pre-enable impulse")
            require_close(speed, ref["signals"]["speed"][i], "pre-enable speed")

    compact_dwell = folder / "dwell.csv.gz"
    rows = read_dwell(compact_dwell if compact_dwell.exists() else folder / "switching.csv")
    ts = [t for t, _ in rows]
    require_close(ts[-1], STOP_MS / 1000, "final dwell", tol=1e-10)
    error, _ = trailing(rows, ts, COMMAND_MS / 1000, STOP_MS / 1000)
    _, tail = trailing(rows, ts, (STOP_MS - TAIL_MS) / 1000, STOP_MS / 1000)
    require_close(error, horizon["checkpoints"][-1]["error_mnms"], "signed dwell impulse")
    require_close(m["end_speed"], sig["speed"][-1], "terminal speed")
    require_close(
        off["error_mnms"], ref["signals"]["error_mnms"][round(STOP_MS / DT_MS)], "base impulse"
    )
    return dict(
        angle_deg=round(config["initial_angle_deg"], 8),
        load_nm=config["load_nm"],
        error_mnms=error,
        tail_torque_rms_mnm=tail,
        speed_rad_s=m["end_speed"],
        first_trim_ms=first,
        benefit_mnms=abs(off["error_mnms"]) - abs(error),
        tail_rms_change_pct=100 * (tail / off["tail_torque_rms_mnm"] - 1),
    )


def analyze(folder, references, analysis):
    refs = {}
    for p in references.glob("*/impulse.json"):
        r = read(p)
        if r["gain"] == 0:
            c = r["config"]
            refs[round(c["initial_angle_deg"], 8), c["load_nm"]] = p.parent
    if analysis["schema"] != "oeal.brake-cutoff.v1" or analysis["tail_ms"] != TAIL_MS:
        raise ValueError("expected matching duration comparison")
    base = {}
    for pt in analysis["points"]:
        off = next(r for r in pt["runs"] if r["delay_ms"] == 0)
        base[pt["angle_deg"], pt["load_nm"]] = next(
            r for r in off["rows"] if r["cutoff_ms"] == STOP_MS
        )
    results = {}
    for path in folder.glob("*/horizon.json"):
        config = read(path)["config"]
        point = round(config["initial_angle_deg"], 8), config["load_nm"]
        if point in results:
            raise ValueError("duplicate experiment")
        results[point] = inspect(path.parent, refs[point], base[point])
    if set(results) != set(POINTS):
        raise ValueError("expected six operating points")
    return dict(
        schema="oeal.deadline-trim.v1",
        cutoff_ms=STOP_MS,
        delay_ms=DELAY_MS,
        lead_ms=TAIL_MS,
        points=[results[p] for p in POINTS],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    for option in ("references", "analysis", "output"):
        p.add_argument("--" + option, type=Path, required=True)
    args = p.parse_args()
    result = analyze(args.folder, args.references, read(args.analysis))
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
