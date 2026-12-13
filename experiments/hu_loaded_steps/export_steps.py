"""Make a portable comparison for the workbench from independently verified endpoints."""

import argparse
import json
from pathlib import Path

import numpy as np
from independent import current, read_npz
from plan import RAW, REG, check, digest, pin, prior, read
from step_review import inspect_all
from verify_steps import ARCHIVE, verify

# isort: split
from design import TICKS, request

SCHEMA = "oeal.hu.step-view.v1"
PREFIX = ("adc_a", "adc_b", "adc_bus", "encoder", "u1", "u2", "applied_even", "applied_odd")


def line(x):
    return json.dumps(x, allow_nan=False, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digital(x, y):
    def any_change(names):
        return np.logical_or.reduce([x[k] != y[k] for k in names])

    changed = any_change(["compare_" + s for s in "abc"])
    flags = [
        *(x[k] != y[k] for k in prior.SENSORS),
        any_change(prior.WORDS[:3]),
        any_change(prior.WORDS[3:]),
        changed[::2],
        changed[1::2],
    ]
    check(len(flags) == len(PREFIX) and all(q.shape == (TICKS,) for q in flags), "event width")
    return sum(q.astype(int) << i for i, q in enumerate(flags)).tolist()


def curves(folder, report):
    # Integer µA for display only. All pass/fail fields use float64 before export.
    wave = {}
    markers = {}
    records = {q["key"]: q for q in report["records"]}

    def load(key):
        row = records[key]
        path = (RAW if row["origin"] == "#142" else folder) / row["trace"]
        pin(path, row["sha256"])
        return read_npz(path, row["n"])

    for key, row in records.items():
        if row["status"] == "complete":
            z = load(key)
            dq = current(z)
            wave[key] = [np.rint(1e6 * a).astype(int).tolist() for a in (dq.real, dq.imag)]
    for q in report["pairs"]:
        if q["complete"]:
            a, d = (q["paths"][k] for k in "AD")
            markers[a] = digital(load(a), load(d))
    return dict(schema=SCHEMA, contract=REG, source=report, dq_ua=wave, flags=markers, bits=PREFIX)


def local_view(folder, spec, jobs):
    request(spec)
    report = inspect_all(folder, jobs, spec)
    check(line(read(folder / "report.json")) == line(report), "local report changed")
    body = line(curves(folder, report))
    return dict(schema=SCHEMA, payload=body, sha256=digest(body.encode()))


def registered_view(jobs=1):
    return curves(ARCHIVE, verify(jobs=jobs))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--input", type=Path, required=True)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    args = cli.parse_args()
    result = local_view(args.folder, read(args.input), args.jobs)
    with args.output.open("x", encoding="utf8") as fp:
        fp.write(line(result) + "\n")
    print(result["sha256"], args.output)
