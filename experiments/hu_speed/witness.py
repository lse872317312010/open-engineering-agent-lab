"""Replay the nine native torque diagnostics selected from actual sampled drives."""

import argparse
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from protocol import CFG, ROOT, SPEC, check, sha, stem

# isort: split
from common import read, write


def select(directory, fixture):
    trace = stem((fixture, "speed", "codes", 2)) + ".npz"
    check(
        sha(directory / trace) == read(directory / "manifest.json")["files"][trace],
        "unexpected source trace",
    )
    direction = math.copysign(1, SPEC["fixtures"][fixture]["increment_rad_s"])
    with np.load(directory / trace, allow_pickle=False) as z:
        start = np.searchsorted(z["edge_half"], 2 * SPEC["step_tick"])
        k = int(start + np.argmin(direction * z["edge_torque_nm"][start:]))
        angle = math.degrees(z["edge_theta_rad"][k]) % 360
        selection = dict(
            trace=trace,
            endpoint=k,
            time_s=float(z["edge_end_s"][k]),
            table_nm=float(z["edge_torque_nm"][k]),
            angle_deg=angle,
            direction=direction,
        )
        return selection, {
            "actual": (float(z["edge_id_a"][k]), float(z["edge_iq_a"][k])),
            "zero": (0.0, 0.0),
            "limit": (0.0, direction * CFG["reference_limit_a"]),
        }


def examine(results, dest, kit, solver):
    rows = {}
    with tempfile.TemporaryDirectory() as temp:
        recipe = Path(temp) / "request.json"
        for fixture in SPEC["fixtures"]:
            selection, points = select(results, fixture)
            solves = {}
            for label, (d, q) in points.items():
                output = dest / fixture / label
                write(recipe, dict(angle_deg=selection["angle_deg"], id_a=d, iq_a=q))
                action = ["--solver", solver] if solver else ["--check"]
                subprocess.run(
                    [
                        sys.executable,
                        ROOT / "benchmarks/hu_field/point.py",
                        recipe,
                        "--kit",
                        kit,
                        "--output",
                        output,
                        *action,
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                )
                field = read(output / "field-point.json")
                torque = field["native_torque_nm"]
                if label == "actual":
                    check(
                        abs(field["table_torque_nm"] - selection["table_nm"]) < 2e-9,
                        "wrong trajectory point",
                    )
                solves[label] = dict(
                    id_a=d,
                    iq_a=q,
                    native_nm=torque,
                    table_nm=field["table_torque_nm"],
                    flux_delta_wb=field["flux_vector_difference_wb"],
                    opposing=selection["direction"] * torque < 0,
                )
                print(fixture, label, f"{torque:+.6f} Nm", flush=True)
            rows[fixture] = dict(**selection, solves=solves)
    summary = dest / "summary.json"
    if solver:
        write(summary, rows)
    else:
        check(read(summary) == rows, "native summary differs from the raw solutions")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("results", type=Path)
    cli.add_argument("native", type=Path)
    cli.add_argument("--kit", type=Path, default=Path.cwd())
    cli.add_argument("--solver", type=Path, help="new solves, omit to check existing native logs")
    a = cli.parse_args()
    examine(a.results, a.native, a.kit.resolve(), a.solver)
