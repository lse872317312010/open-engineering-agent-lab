"""Execute and audit a single trace, a block, or the registered paired matrix."""

import argparse
import math
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from paired import (
    CFG,
    CONTRACT,
    FOLLOWUP,
    PLAN,
    REG,
    START,
    cells,
    check,
    followup,
    prepare_input,
    selection,
    sha,
    write,
)

# isort: split
from audit import MapCheck
from engine import Bench, compile_step
from verify_pairs import anchor, audit, compare, ends, raw_hashes


def sectors(c, z):
    last = ends(z)
    angle = z["edge_theta_rad"][last]
    travel = c.direction * np.degrees(angle - angle[START])
    error = z["edge_speed_rad_s"][last] - z["reference_rad_s"]
    result = []
    for n in range(4):
        indices = np.flatnonzero(
            (np.arange(len(last)) >= START) & (travel >= 90 * n) & (travel < 90 * (n + 1))
        )
        check(len(indices) > 0, "sector unavailable")
        k = int(indices[np.argmax(abs(error[indices]))])
        j = int(last[k])
        theta = math.degrees(angle[k])
        dq = complex(z["edge_id_a"][j], z["edge_iq_a"][j])
        requests = []
        for shift in c.shifts:
            local = dq * np.exp(-4j * math.radians(shift))
            requests.append(
                dict(angle_deg=float((theta + shift) % 360), id_a=local.real, iq_a=local.imag)
            )
        result.append(
            dict(
                key=c.key,
                sector=n,
                tick=k,
                edge=j,
                time_ms=(k + 1) * 0.05,
                angle_deg=theta,
                travel_deg=float(travel[k]),
                speed_error_rad_s=float(error[k]),
                table_nm=float(z["edge_torque_nm"][j]),
                phase_current_a=[float(z["edge_i" + p + "_a"][j]) for p in "abc"],
                flux_ab_wb=[float(z["edge_flux_" + axis + "_wb"][j]) for axis in ("alpha", "beta")],
                requests=requests,
            )
        )
    return result


def initialize(sources, table, library, output, anchors, raw):
    global worker
    worker = (
        Bench(sources, table, library),
        MapCheck(sources / "plant.json.gz", CFG),
        output,
        anchors,
        raw,
    )


def task(c):
    bench, table, folder, anchors, raw = worker
    z = bench.run(c)
    row, signal = audit(c, z, table, bench.tuning[c.direction][1])
    if c.anchor:
        with np.load(anchors / (c.key + ".npz"), allow_pickle=False) as a:
            row["anchor"] = anchor(c, z, dict(a))
    if c.witness:
        row["sectors"] = sectors(c, z)
    name = c.key + ".npz"
    np.savez_compressed(folder / name, **signal)
    row.update(trace=name, sha256=sha(folder / name), arrays=raw_hashes(z))
    if raw:
        np.savez_compressed(folder / (c.key + "-full.npz"), **z)
    write(folder / (c.key + ".json"), row)
    print(c.key, "PASS" if row["passed"] else "FAIL", round(row["worst_rms_rad_s"], 6), flush=True)
    return row


def assemble(folder, rows):
    extra = "alpha_i" in rows[0]
    full = len(rows) == 128
    reports = [r["anchor"] for r in rows if "anchor" in r]
    result = dict(
        schema=REG["schema"] if extra else PLAN["schema"],
        contract=sha(FOLLOWUP if extra else CONTRACT),
        evidence_level=PLAN["evidence_level"],
        cases=rows,
        comparisons=compare(rows) if full else [],
        transfer=bool(full and len(reports) == 4 and all(r["passed"] for r in reports)),
    )
    write(folder / "report.json", result)
    return result


def run(folder, sources, anchors, selected, jobs, raw):
    folder.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
        table = prepare_input(sources, Path(temp))
        library = compile_step(Path(temp))
        with ProcessPoolExecutor(
            max_workers=jobs,
            initializer=initialize,
            initargs=(sources, table, library, folder, anchors, raw),
        ) as pool:
            rows = list(pool.map(task, selected))
    return assemble(folder, rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--sources", type=Path, default=Path.cwd())
    cli.add_argument("--anchors", type=Path)
    cli.add_argument("--jobs", type=int, default=1)
    cli.add_argument("--cell", action="append")
    cli.add_argument("--block", choices=["Ar", "Af", "Br", "Bf", "G", "C"])
    cli.add_argument(
        "--full", action="store_true", help="also write every raw array of each selected trace"
    )
    a = cli.parse_args()
    matrix = selection(a.block)
    if a.cell:
        matrix = [c for c in cells() + followup() if c.key in a.cell]
        check(len(matrix) == len(a.cell) and not a.block, "invalid cell selection")
        check(len({c in cells() for c in matrix}) == 1, "separate the two protocols")
    sources = a.sources.resolve()
    report = run(
        a.folder.resolve(), sources, a.anchors or sources / "anchors", matrix, a.jobs, a.full
    )
    print(len(report["cases"]), "verified trajectories", len(report["comparisons"]), "pairs")
