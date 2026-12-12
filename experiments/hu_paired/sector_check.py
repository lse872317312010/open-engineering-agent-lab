"""Verify native two-dimensional slice points at registered absolute-error maxima."""

import argparse
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from paired import HERE, START, cells, check, read, sha, write

# isort: split
import sys

from common import same_report

sys.path.insert(0, str(HERE.parent))
from hu_inertia.witness import PROTOCOL, point, vector  # noqa: E402


def pick(c, row, signal):
    angle = signal["theta"]
    deg = np.degrees(angle - angle[START]) * c.direction
    error = signal["speed"] - c.direction * 10
    result = row["sectors"]
    check(len(result) == 4 and c.witness, "invalid witness scope")
    for n, q in enumerate(result):
        ks = np.flatnonzero((deg >= 90 * n) & (deg < 90 * (n + 1)) & (np.arange(len(deg)) >= START))
        i = int(ks[np.argmax(abs(error[ks]))])
        check(q["tick"] == i and q["key"] == c.key and q["sector"] == n, "wrong sector or peak")
        check(
            abs(q["time_ms"] - (i + 1) / 20) < 1e-10
            and abs(q["speed_error_rad_s"] - error[i]) < 1e-12,
            "time/velocity mismatch",
        )
        check(
            abs(q["table_nm"] - signal["torque"][i]) < 1e-12
            and abs(q["angle_deg"] - math.degrees(angle[i])) < 1e-10,
            "table point",
        )
        check(abs(q["travel_deg"] - deg[i]) < 1e-10, "sector travel")
        for r, shift in zip(q["requests"], c.shifts, strict=True):
            local = (signal["id"][i] + 1j * signal["iq"][i]) * np.exp(-4j * math.radians(shift))
            check(abs(local - complex(r["id_a"], r["iq_a"])) < 1e-12, "wrong dq request")
            check(
                abs(r["angle_deg"] - (math.degrees(angle[i]) + shift) % 360) < 1e-10,
                "wrong packet position",
            )
    return result


def solve(q, dest, kit, solver):
    folder = dest / q["key"] / str(q["sector"])
    pts = [point(folder / str(i), request, kit, solver) for i, request in enumerate(q["requests"])]
    for i, r in enumerate(pts):
        check(sha(folder / str(i) / "trial.ans") == r["solution_sha256"], "native solution hash")
        check(
            max(abs(np.array(r["phase_currents_a"]) - q["phase_current_a"])) < 2e-12, "common ABC"
        )
    check(abs(np.mean([r["table_torque_nm"] for r in pts]) - q["table_nm"]) < 2e-9, "table torque")
    check(abs(vector(pts, "table_flux_abc_wb") - complex(*q["flux_ab_wb"])) < 3e-10, "table flux")
    value = float(np.mean([r["native_torque_nm"] for r in pts]))
    delta = value - q["table_nm"]
    return dict(
        key=q["key"],
        sector=q["sector"],
        tick=q["tick"],
        time_ms=q["time_ms"],
        travel_deg=q["travel_deg"],
        speed_error_rad_s=q["speed_error_rad_s"],
        peak_headroom_rad_s=0.20 - abs(q["speed_error_rad_s"]),
        native_nm=value,
        table_nm=q["table_nm"],
        delta_nm=delta,
        one_tick_rad_s=abs(delta) * 0.00005 / 0.002,
        flux_delta_wb=abs(vector(pts, "native_flux_abc_wb") - complex(*q["flux_ab_wb"])),
        slots=[
            {
                k: r[k]
                for k in (
                    "request",
                    "native_torque_nm",
                    "table_torque_nm",
                    "solution_sha256",
                    "nodes",
                    "elements",
                )
            }
            for r in pts
        ],
    )


def verify(records, dest, kit, solver, jobs):
    if solver:
        check(sha(solver) == PROTOCOL["xfemm_sha256"], "unregistered binary")
        dest.mkdir(exist_ok=False, parents=True)
    inputs = []
    for c in cells():
        if c.witness:
            data = read(records / (c.key + ".json"))
            file = records / (c.key + ".npz")
            check(sha(file) == data["sha256"], "trace mismatch")
            with np.load(file, allow_pickle=False) as z:
                inputs.extend(pick(c, data, dict(z)))

    def work(q):
        result = solve(q, dest, kit, solver)
        print(q["key"], q["sector"], result["delta_nm"], flush=True)
        return result

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(work, inputs))
    if solver:
        write(dest / "summary.json", results)
    else:
        same_report(results, read(dest / "summary.json"))
    print(len(results), "peaks verified", sum(len(r["slots"]) for r in results), "solves")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("records", type=Path)
    cli.add_argument("dest", type=Path)
    cli.add_argument("--sources", type=Path, default=Path.cwd())
    cli.add_argument("--solver", type=Path)
    cli.add_argument("--jobs", type=int, default=1)
    a = cli.parse_args()
    verify(a.records, a.dest, a.sources.resolve(), a.solver, a.jobs)
