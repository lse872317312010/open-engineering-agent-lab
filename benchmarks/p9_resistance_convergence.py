"""Retest decision changes at quarter dwells with the two-step fixture calibration held fixed."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from p9_deadtime_bridge import SPEC
from p9_resistance_experiment import single, write_json
from p9_resistance_verify import inspect
from p9_target_loop import sha
from p9_target_verify import field_reader

CONTROLS = ("Bpos-25C-500ns-compensated_pole", "Bneg-25C-500ns-compensated_pole")


def selected(coarse, fine):
    return [
        (a, b)
        for a, b in zip(coarse, fine, strict=True)
        if a["key"] in CONTROLS
        or (a["passed"], a["steady"]["passed"]) != (b["passed"], b["steady"]["passed"])
    ]


def run(table, upstream, out, jobs, verify_only=False):
    def read(p):
        return json.loads((out / p).read_bytes())

    cases = {c["key"]: c for c in SPEC["cases"]}
    pairs = selected(read("primary/report.json")["runs"], read("refined/report.json")["runs"])
    work = [
        (
            table,
            upstream,
            out,
            cases[b["case"]],
            b["temperature_c"],
            b["deadtime_ns"],
            b["method"],
            4,
        )
        for _, b in pairs
    ]
    zero, field = field_reader(table)
    records = []
    segments = 0
    if not verify_only:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            list(pool.map(single, work))
    for a, b in pairs:
        r = read("quarter/" + b["key"] + "/score.json")
        if not (r["key"] == a["key"] == b["key"] and r["fit_sha256"] == b["fit_sha256"]):
            raise ValueError("convergence must use the same case and refined calibration")
        fit = read(f"commissioning/{b['temperature_c']}C-2/fit.json")
        w, e, _ = inspect(out / "quarter" / r["key"], r, fit, zero, field)
        segments += e["segments"]
        with np.load(out / "refined" / r["key"] / "signals.npz") as f:
            n = min(len(w["tick"]), len(f["tick"]))
            difference = float(abs(w["speed_rad_s"][:n] - f["speed_rad_s"][:n]).max())
        records.append(
            dict(
                key=r["key"],
                reason="matched control" if r["key"] in CONTROLS else "decision change",
                passed=[a["passed"], b["passed"], r["passed"]],
                steady=[v["steady"]["passed"] for v in (a, b, r)],
                in_band=[v["hold"]["in_band_samples"] for v in (a, b, r)],
                peak_errors=[v["hold"]["peak_error_rad_s"] for v in (a, b, r)],
                peak_speed_difference_from_two_rad_s=difference,
                score=r,
            )
        )
    write_json(
        out / "quarter/report.json",
        dict(
            schema="oeal.p9.resistance-quarter.v1",
            runs=records,
            segments=segments,
            control_ticks=sum(r["score"]["ticks"] for r in records),
            calibration_substeps=2,
            primary_sha256=sha(out / "primary/report.json"),
            refined_sha256=sha(out / "refined/report.json"),
        ),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("table", "upstream", "output"):
        cli.add_argument("--" + k, type=Path, required=True)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=3)
    cli.add_argument(
        "--verify-only",
        action="store_true",
        help="rebuild the report from existing raw quarter-dwell results",
    )
    a = cli.parse_args()
    run(a.table, a.upstream, a.output, a.jobs, a.verify_only)
