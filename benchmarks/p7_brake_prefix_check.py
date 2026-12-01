"""Check a 94 ms native SPMSM stop against the 96 ms run under the same heavy load."""

import argparse
import csv
import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from itertools import pairwise
from pathlib import Path

STOP_S = 0.094
TIME_TOL_S = 1e-10


def agree(x, y, tolerance, label):
    if not math.isfinite(x) or not math.isfinite(y) or abs(x - y) > tolerance:
        raise ValueError(f"{label} mismatch: {x}, {y}")


def prefix(short, long):
    """Hash all exact rows, including their header, and require a longer reference file."""
    digest = hashlib.sha256()
    with short.open("rb") as a, long.open("rb") as b:
        count = 0
        for line in a:
            if line != b.readline():
                raise ValueError(f"{short.name} differs at line {count + 1}")
            count += 1
            digest.update(line)
        if count < 2 or not b.readline():
            raise ValueError(f"{short.name} needs a nonempty proper prefix")
    return dict(data_rows=count - 1, sha256=digest.hexdigest())


def at(times, values, t):
    if t < times[0] - TIME_TOL_S or t > times[-1] + TIME_TOL_S:
        raise ValueError("requested time outside dwell measurements")
    i = max(1, min(bisect_left(times, t), len(times) - 1))
    w = max(0, min(1, (t - times[i - 1]) / (times[i] - times[i - 1])))
    return values[i - 1] + w * (values[i] - values[i - 1])


def integrals(times, errors, start, end):
    left, right = bisect_right(times, start), bisect_left(times, end)
    vertices = [
        (start, at(times, errors, start)),
        *zip(times[left:right], errors[left:right], strict=True),
        (end, at(times, errors, end)),
    ]
    segments = [(t1 - t0, a, b) for (t0, a), (t1, b) in pairwise(vertices)]
    signed = math.fsum(dt * (a + b) / 2 for dt, a, b in segments)
    square = math.fsum(dt * (a * a + a * b + b * b) / 3 for dt, a, b in segments)
    return signed, math.sqrt(square / (end - start))


def inspect(short, long):
    config = short.joinpath("effective-protocol.json").read_bytes()
    if config != long.joinpath("effective-protocol.json").read_bytes():
        raise ValueError("effective protocols differ")
    proto = json.loads(config)
    full = json.loads((long / "impulse.json").read_bytes())
    early = json.loads((short / "horizon.json").read_bytes())
    digest = hashlib.sha256(config).hexdigest()
    if full["config"]["protocol_sha256"] != digest or early["config"]["protocol_sha256"] != digest:
        raise ValueError("invalid report provenance")
    delay = full["enable_ms"]
    if (
        full["config"]["initial_angle_deg"] != 5.28
        or full["config"]["load_nm"] != 0.084
        or full["config"]["field_substeps"] != 1
        or delay not in (0, 76, 92)
        or delay != proto.get("impulse_enable_ms", 0)
    ):
        raise ValueError("unexpected heavy-load protocol")
    names = ["switching.csv", "thermal.csv", "control.csv"]
    if delay:
        names.append("impulse-control.csv")
    hashes = {n: prefix(short / n, long / n) for n in names}
    with (short / "switching.csv").open() as f:
        rows = [(float(r["end_s"]), float(r["torque_nm"])) for r in csv.DictReader(f)]
    times = [t for t, _ in rows]
    if any(t1 <= t0 for t0, t1 in pairwise(times)):
        raise ValueError("nonmonotonic native dwell clock")
    m = early["metrics"]
    agree(m["command_ms"], 0.25, 1e-9, "command time")
    agree(m["target_mnm"], -120, 1e-9, "reference torque")
    agree(times[-1], STOP_S, TIME_TOL_S, "native stop")
    agree(m["end_ms"] / 1000, STOP_S, TIME_TOL_S, "reported stop")
    errors = [1000 * nm - m["target_mnm"] for _, nm in rows]
    error, _ = integrals(times, errors, m["command_ms"] / 1000, STOP_S)
    _, rms = integrals(times, errors, STOP_S - 0.00375, STOP_S)
    sig = full["signals"]
    agree(sig["ms"][-1], 96, 1e-8, "full horizon")
    i = min(range(len(sig["ms"])), key=lambda j: abs(sig["ms"][j] - 1000 * STOP_S))
    agree(sig["ms"][i] / 1000, STOP_S, TIME_TOL_S, "reference sample")
    agree(error, early["checkpoints"][-1]["error_mnms"], 1e-7, "early impulse integral")
    agree(error, sig["error_mnms"][i], 1e-7, "reference impulse integral")
    agree(m["end_speed"], sig["speed"][i], 1e-8, "end speed")
    with (short / "thermal.csv").open() as f:
        *_, last = csv.DictReader(f)
    agree(float(last["time_s"]), STOP_S, TIME_TOL_S, "thermal end time")
    request = m["target_mnm"] * (STOP_S - m["command_ms"] / 1000)
    agree(error + request, early["checkpoints"][-1]["actual_mnms"], 1e-7, "actual impulse")
    return dict(
        delay_ms=delay,
        actual_impulse_mnms=error + request,
        request_impulse_mnms=request,
        short_stop_ms=1000 * STOP_S,
        long_stop_ms=96,
        protocol_sha256=digest,
        error_mnms=error,
        long_error_mnms=sig["error_mnms"][i],
        torque_rms_last_3p75ms_mnm=rms,
        speed_rad_s=m["end_speed"],
        long_speed_rad_s=sig["speed"][i],
        end_temperatures_c=[float(last[f"temp_{phase}_c"]) for phase in "abc"],
        prefix=hashes,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pair",
        nargs=2,
        type=Path,
        action="append",
        required=True,
        metavar=("SHORT_RUN", "LONG_RUN"),
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    checked = sorted([inspect(*p) for p in args.pair], key=lambda row: row["delay_ms"])
    if [r["delay_ms"] for r in checked] != [0, 76, 92]:
        raise ValueError("supply one native pair per published delay")
    args.output.write_text(
        json.dumps(
            dict(schema="oeal.brake-prefix-check.v1", runs=checked), indent=2, allow_nan=False
        )
        + "\n"
    )
