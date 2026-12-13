"""Evaluate user-supplied period means with the fixed junction model, entirely offline."""

import argparse
import base64
import csv
import io
import json
from pathlib import Path

import numpy as np
from audit import network, same
from heat import DT, PROTOCOL, ROOT, TICKS, audit_tail, check, sha, verified, write_json
from history import absmax, read_power, registry

TRACE_PIN = "9ad02f3ca488ccfb5bb8d31d5e63256fee430233711eeb548a8670876fb22b7f"
RULES = json.loads(
    verified((ROOT / "trace-contract.json").read_bytes(), TRACE_PIN, "trace contract")
)
BASE = RULES["input"]["required"]
DEVICES = RULES["input"]["optional_together"]
FILE_LIMIT = 16 * 1024**2
REVIEW = ROOT / "evidence" / "registered" / "review.json"


def reference():
    study = json.loads(verified(REVIEW.read_bytes(), RULES["registered_review_sha256"], "study"))
    check(study["contract_sha256"] == PROTOCOL and study["summary"]["passed"], "unqualified source")
    return network(study["curve"])


def parse(raw):
    check(0 < len(raw) <= FILE_LIMIT, "empty or oversized CSV")
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    try:
        header = next(reader, None)
        check(header in (BASE, BASE + DEVICES), "expected four or ten SI columns")
        cols = []
        for k, values in enumerate(reader):
            check(
                k < TICKS and len(values) == len(header) and values[0] == str(k),
                f"gap, invalid tick or column count at {k}",
            )
            cols.append([float(v) for v in values[1:]])
    except (csv.Error, OverflowError) as e:
        raise ValueError("malformed CSV") from e
    check(len(cols) > 0, "no data")
    table = np.array(cols, dtype="<f8")
    check(np.isfinite(table).all() and (table >= 0).all(), "expected finite, nonnegative values")
    check(
        absmax(table[:, 0] - DT * np.arange(1, len(cols) + 1)) <= RULES["input"]["time_abs_s"],
        "expected period-end times in seconds",
    )
    with np.errstate(over="raise", invalid="raise"):
        try:
            total = table[:, 1] + table[:, 2]
            if len(header) > 4:
                check(
                    absmax(table[:, 3:].sum(axis=1) - total) <= RULES["input"]["allocation_abs_w"],
                    "device allocation does not match bridge watts",
                )
        except FloatingPointError as e:
            raise ValueError("power sum overflow") from e
    return {k: table[:, i + 1].copy() for i, k in enumerate(header[2:])}


def analyze(powers, net):
    total = powers["series_w"] + powers["switch_w"]
    hi = net.filter(total)
    lo = net.filter(total / 6)
    err = absmax(hi - audit_tail(net, total))
    check(
        np.isfinite(hi).all() and err <= RULES["test"]["closed_form_abs_k"],
        "step response cross-check failed",
    )
    waves = dict(
        powers,
        upper_k=hi,
        lower_k=lo,
        upper_switch_k=net.filter(powers["switch_w"]),
        upper_series_k=net.filter(powers["series_w"]),
    )
    tolerance = RULES["test"]["allocation_abs_k"]
    check(
        absmax(hi - lo * 6) <= tolerance
        and absmax(hi - waves["upper_switch_k"] - waves["upper_series_k"]) <= tolerance,
        "superposition failed",
    )
    info = dict(
        ticks=total.size,
        allocated=DEVICES[0] in powers,
        energy_j=float(total.sum() * DT),
        peak_upper_k=float(hi.max()),
        peak_lower_k=float(lo.max()),
        peak_tick=int(hi.argmax()),
        fft_error_k=err,
    )
    if info["allocated"]:
        # Integrate each device's history first. The hottest device can change every tick.
        all_k = np.stack([net.filter(powers[k]) for k in DEVICES])
        for i, y in enumerate(all_k):
            waves[f"device_{i + 1}_k"] = y
        hottest = all_k.max(axis=0)
        which = (all_k.argmax(axis=0) + 1).astype("<i4")
        check(
            np.isfinite(all_k).all()
            and absmax(hi - all_k.sum(axis=0)) <= tolerance
            and np.all(hottest >= lo - tolerance)
            and np.all(hottest <= hi + tolerance),
            "device temperatures do not partition total rise",
        )
        waves.update(hot_k=hottest, hot_device=which)
        at = int(hottest.argmax())
        info.update(hot_device=int(which[at]), hot_tick=at, peak_hot_k=float(hottest[at]))
    return info, waves


def record(file):
    check(file.stat().st_size <= FILE_LIMIT, "CSV exceeds 16 MiB")
    raw = file.read_bytes()
    summary, waves = analyze(parse(raw), reference())
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **waves)
    data = buffer.getvalue()
    obj = dict(
        schema="oeal.junction.trace.v1",
        evidence_level="user_input_model_simulated",
        input_sha256=sha(raw),
        model_sha256=RULES["registered_review_sha256"],
        contract_sha256=TRACE_PIN,
        tick_s=DT,
        summary=summary,
        columns=list(waves),
        payload_sha256=sha(data),
        payload=base64.b64encode(data).decode("ascii"),
    )
    return obj, waves


def solve(file, report):
    obj, _ = record(file)
    write_json(report, obj)
    return obj["summary"]


def verify(file, report):
    check(report.stat().st_size <= 2 * FILE_LIMIT, "oversized report")
    obj, waves = record(file)
    # Regenerate the entire NPZ from the original CSV. Never execute user-supplied data
    # or decompress an untrusted archive to check a report on the producing host.
    same(json.loads(report.read_bytes()), obj, tol=0.0)
    return obj["summary"], waves


def export(key, target, folder):
    rows = [(r, spec) for r, spec in registry() if r["key"] == key]
    check(len(rows) == 1, "unknown natural trajectory")
    sw, series, _ = read_power(*rows[0], folder)
    with target.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(BASE)
        writer.writerows(zip(range(TICKS), DT * np.arange(1, TICKS + 1), series, sw, strict=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = parser.add_subparsers(dest="action", required=True)
    template = tasks.add_parser("export")
    template.add_argument("--key", required=True)
    template.add_argument("--inputs", type=Path)
    template.add_argument("--csv", type=Path, required=True)
    for mode in ("solve", "verify"):
        command = tasks.add_parser(mode)
        command.add_argument("--csv", type=Path, required=True)
        command.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "export":
        export(args.key, args.csv, args.inputs)
    elif args.action == "solve":
        print(solve(args.csv, args.report))
    else:
        print(verify(args.csv, args.report)[0])
