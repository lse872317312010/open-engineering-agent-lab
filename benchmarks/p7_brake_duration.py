"""Re-evaluate signed impulse and trailing torque on causal pre-stop drive histories."""

import argparse
import csv
import gzip
import hashlib
import json
import math
from bisect import bisect_right
from itertools import groupby, pairwise
from pathlib import Path
from tempfile import NamedTemporaryFile

POINTS = ((0.28, 0.042), (5.28, 0.084), (7.78, 0.063), (10.28, 0.042), (3.0, 0.075), (8.5, 0.05))
DELAYS = (0, 76, 92)
CUTOFFS = (80, 84, 88, 92, 93, 94, 95, 96)
TAIL_MS = 3.75
COMMAND_MS = 0.25
TARGET_MNM = -120
DT_MS = 0.05
TOLERANCE_MNMS = 1e-9


def extract_dwell(native, destination):
    """Export the two original dwell columns covering the earliest window to the last cutoff."""
    start = (CUTOFFS[0] - TAIL_MS) / 1000
    end = CUTOFFS[-1] / 1000
    previous = None
    first_written = False
    last_time = -math.inf
    with native.open() as source, NamedTemporaryFile(dir=destination.parent, delete=False) as tmp:
        temp_path = Path(tmp.name)
        try:
            with gzip.GzipFile(filename="", mode="wb", fileobj=tmp, mtime=0) as packed:
                packed.write(b"end_s,torque_nm\n")
                for row in csv.DictReader(source):
                    t = float(row["end_s"])
                    if not math.isfinite(t) or t <= last_time:
                        raise ValueError("nonmonotone dwell source")
                    last_time = t
                    record = (row["end_s"] + "," + row["torque_nm"] + "\n").encode("ascii")
                    if t <= start:
                        previous = record
                        continue
                    if not first_written:
                        if previous is None:
                            raise ValueError("no dwell endpoint preceding the trailing windows")
                        packed.write(previous)
                        first_written = True
                    packed.write(record)
                    if t >= end:
                        break
                if not first_written or last_time < end - 1e-12:
                    raise ValueError("missing final dwell endpoint")
            tmp.flush()
            temp_path.replace(destination)
        finally:
            temp_path.unlink(missing_ok=True)


def read_dwell(path):
    """Read native endpoints or a lossless two-column extract covering all trailing windows."""
    with gzip.open(path, "rt") if path.suffix == ".gz" else path.open() as f:
        samples = [(float(r["end_s"]), float(r["torque_nm"])) for r in csv.DictReader(f)]
    if len(samples) < 2 or any(not math.isfinite(v) for sample in samples for v in sample):
        raise ValueError("invalid dwell samples")
    if any(t1 <= t0 for (t0, _), (t1, _) in pairwise(samples)):
        raise ValueError("dwell timestamps must increase")
    return samples


def trailing(samples, times, start, stop):
    """Integrate error and squared error exactly for linearly interpolated dwell torque."""
    if not times[0] <= start < stop or stop > times[-1] + 1e-12:
        raise ValueError("incomplete time coverage for the trailing window")
    i = bisect_right(times, start) - 1
    j = min(bisect_right(times, stop), len(times) - 1)
    total = square = 0
    for k in range(i, j):
        t0, y0 = samples[k]
        t1, y1 = samples[k + 1]
        left, right = max(start, t0), min(stop, t1)
        if right <= left:
            continue
        slope = (y1 - y0) / (t1 - t0)
        a = 1000 * (y0 + slope * (left - t0)) - TARGET_MNM
        b = 1000 * (y0 + slope * (right - t0)) - TARGET_MNM
        total += (right - left) * (a + b) / 2
        square += (right - left) * (a * a + a * b + b * b) / 3
    return total, math.sqrt(square / (stop - start))


def metrics(report, path):
    signals = report["signals"]
    times, errors, speeds = (signals[k] for k in ("ms", "error_mnms", "speed"))
    if (
        len(times) != 1921
        or any(abs(t - i * DT_MS) > 1e-8 for i, t in enumerate(times))
        or len(errors) != len(times)
        or len(speeds) != len(times)
        or not all(math.isfinite(v) for data in (times, errors, speeds) for v in data)
    ):
        raise ValueError("expected 96 ms of finite values on the 50 microsecond clock")
    if abs(errors[-1] - report["scores"]["final_error_mnms"]) > 1e-8:
        raise ValueError("terminal impulse trace disagrees with run score")
    delay = report["enable_ms"]
    first = None
    if delay:
        control = report["control"]
        for ms, trim in zip(control["ms"], control["trim_a"], strict=True):
            if not all(map(math.isfinite, (ms, trim))) or abs(trim) > 0.0375 + 1e-10:
                raise ValueError("invalid trim sample")
            if abs(trim) > 1e-10 and first is None:
                first = ms
        if first is None or abs(first - COMMAND_MS - delay) > 1e-8:
            raise ValueError("unexpected time of first applied trim")
    elif report["control"] is not None:
        raise ValueError("unexpected active control record for off")
    data = read_dwell(path)
    dwell_times = [t for t, _ in data]
    out = []
    for stop in CUTOFFS:
        start = stop - TAIL_MS
        left, right = round(start / DT_MS), round(stop / DT_MS)
        delta, rms = trailing(data, dwell_times, start / 1000, stop / 1000)
        if abs(delta - (errors[right] - errors[left])) > 1e-7:
            raise ValueError(f"dwell integral disagrees with impulse trace at {stop} ms")
        out.append(
            dict(
                cutoff_ms=stop,
                error_mnms=errors[right],
                speed_rad_s=speeds[right],
                tail_torque_rms_mnm=rms,
                active_ms=max(0.0, stop - first) if first else 0.0,
            )
        )
    return dict(delay_ms=delay, first_trim_ms=first, rows=out)


def improvement_windows(times, comparisons):
    """Inclusive consecutive sample ranges of strict benefit in every operating point."""
    if not comparisons:
        raise ValueError("at least one paired operating point is required")
    if any(len(off) != len(times) or len(on) != len(times) for off, on in comparisons):
        raise ValueError("paired impulse histories must share the complete clock")
    hits = (
        all(abs(off[i]) - abs(on[i]) > TOLERANCE_MNMS for off, on in comparisons)
        for i in range(len(times))
    )
    intervals = []
    for passed, group in groupby(enumerate(hits), key=lambda sample: sample[1]):
        if passed:
            indices = [i for i, _ in group]
            intervals.append(
                dict(
                    start_ms=round(times[indices[0]], 8),
                    end_ms=round(times[indices[-1]], 8),
                    samples=len(indices),
                )
            )
    return intervals


def analyze(paths):
    groups, model = {}, None
    shared_clock = None
    histories = {}
    for path in paths:
        report = json.loads(path.read_bytes())
        config = report["config"]
        key = (round(config["initial_angle_deg"], 8), config["load_nm"])
        delay = report["enable_ms"]
        raw = path.with_name("effective-protocol.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != config["protocol_sha256"]:
            raise ValueError("effective protocol hash mismatch")
        case = json.loads(raw)
        if (
            report["schema"] != "oeal.impulse-feedback.v1"
            or config["field_substeps"] != 1
            or key not in POINTS
            or abs(math.degrees(case["initial_theta_mechanical_rad"]) - key[0]) > 1e-8
            or case["load_schedule"] != [[0, 0.0], [7, key[1]]]
            or case["iq_schedule"] != [[0, 0.6], [5, -0.6]]
            or delay not in DELAYS
            or report["scores"]["off_ms"] is not None
            or case["sample_period_s"] != DT_MS / 1000
            or config["brake_ramp_ms"] != 19
            or case.pop("impulse_enable_ms", 0) != delay
            or case.pop("impulse_gain_a_per_nms", 0) != report["gain"]
            or report["gain"] != (65 if delay else 0)
            or case.pop("impulse_load_scale", 1) != 1
            or report["load_scale"] != 1
            or (
                delay
                and (
                    case.pop("impulse_trim_limit_a", None) != 0.0375
                    or report.get("trim_limit_a") != 0.0375
                )
            )
        ):
            raise ValueError("unexpected drive or control settings")
        physical = {
            k: v
            for k, v in config.items()
            if k not in ("protocol_sha256", "load_nm", "initial_angle_deg")
        }
        physical["fixed_protocol"] = {
            k: v
            for k, v in case.items()
            if k not in ("initial_theta_mechanical_rad", "load_schedule")
        }
        if model is not None and model != physical:
            raise ValueError("model or protection settings differ across studies")
        model = physical
        if shared_clock is None:
            shared_clock = report["signals"]["ms"]
        elif shared_clock != report["signals"]["ms"]:
            raise ValueError("trajectory clocks differ between cases")
        histories[key, delay] = report["signals"]["error_mnms"]
        group = groups.setdefault(key, {})
        if delay in group:
            raise ValueError("duplicate timing choice")
        compact = path.with_name("dwell.csv.gz")
        group[delay] = metrics(
            report, compact if compact.exists() else path.with_name("switching.csv")
        )
    if set(groups) != set(POINTS) or any(set(g) != set(DELAYS) for g in groups.values()):
        raise ValueError("expected six operating points, each with all three timings")
    points = []
    for angle, load in POINTS:
        group = groups[angle, load]
        ref = group[0]["rows"]
        for run in group.values():
            for base, row in zip(ref, run["rows"], strict=True):
                if not row["active_ms"] and any(
                    abs(row[k] - base[k]) > 1e-8
                    for k in ("error_mnms", "tail_torque_rms_mnm", "speed_rad_s")
                ):
                    raise ValueError("plant differs from off before trim activation")
                row["benefit_mnms"] = abs(base["error_mnms"]) - abs(row["error_mnms"])
        points.append(dict(angle_deg=angle, load_nm=load, runs=[group[d] for d in DELAYS]))
    return dict(
        schema="oeal.brake-cutoff.v1",
        cutoffs_ms=list(CUTOFFS),
        tail_ms=TAIL_MS,
        command_ms=COMMAND_MS,
        points=points,
        improvement_windows=dict(
            sample_ms=DT_MS,
            tolerance_mnms=TOLERANCE_MNMS,
            runs=[
                dict(
                    delay_ms=d,
                    intervals=improvement_windows(
                        shared_clock, [(histories[key, 0], histories[key, d]) for key in POINTS]
                    ),
                )
                for d in DELAYS
                if d
            ],
        ),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reports", type=Path, nargs="+")
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument(
        "--extract-dwell",
        action="store_true",
        help="save compact dwell.csv.gz beside each native impulse report before analysis",
    )
    args = cli.parse_args()
    if args.extract_dwell:
        for path in args.reports:
            extract_dwell(path.with_name("switching.csv"), path.with_name("dwell.csv.gz"))
    args.output.write_text(json.dumps(analyze(args.reports), indent=2, allow_nan=False) + "\n")
