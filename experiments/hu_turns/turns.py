"""Run the fixed three-turn experiment inside the extended replay kit."""

import argparse
import math
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "hu_paired"))
from paired import (  # noqa: E402
    CFG,
    CYCLE,
    START,
    TICKS,
    Response,
    check,
    prepare_input,
    read,
    sha,
    write,
)

# isort: split
from audit import MapCheck  # noqa: E402
from engine import Bench, compile_step  # noqa: E402
from verify_pairs import audit, raw_hashes  # noqa: E402

CONTRACT = HERE / "contract.json"
PLAN = read(CONTRACT)
PARENT = ROOT / "expected/C/report.json"
check(sha(PARENT) == PLAN["parent_report_sha256"], "parent report")
BASE = {r["key"]: r for r in read(PARENT)["cases"]}
check(TICKS == CYCLE * 3 == 40860 and START == 620, "clock drift")


@dataclass(frozen=True)
class Trial(Response):
    plant_j_kg_m2: float

    @property
    def parent(self):
        return super().key

    @property
    def key(self):
        return f"j{round(self.plant_j_kg_m2 * 1e6)}-{self.parent}"


def trials():
    fixed = PLAN["fixed"]
    axes = PLAN["axes"]
    cells = [
        Trial(
            fixed["packets"],
            fixed["outer"],
            inner,
            d,
            fixed["fixture"],
            fixed["seed"],
            n,
            fixed["alpha_i"],
            j,
        )
        for j, d, inner, n in product(
            axes["plant_j_kg_m2"], axes["direction"], axes["inner"], axes["n"]
        )
    ]
    check(len(cells) == len({c.key for c in cells}) == 24, "matrix")
    check(all(c.parent in BASE and BASE[c.parent]["passed"] for c in cells), "parent selection")
    return cells


def periods(c, trace):
    speed, position = trace["speed"], trace["theta"]
    error = speed - c.direction * 10
    rms = np.sqrt(np.convolve(error[START:] ** 2, np.ones(200) / 200, mode="valid"))
    endpoints = np.arange(START + 199, TICKS)
    check(len(rms) == len(endpoints) == 40041, "window count")
    first = np.r_[
        endpoints[rms > 0.12],
        np.flatnonzero(abs(error[START:]) > 0.2) + START,
        np.flatnonzero(trace["phase"] >= 0.95),
    ]
    parts = []
    for index in range(3):
        lo = index * CYCLE
        stop = lo + CYCLE
        mask = (endpoints >= lo) & (endpoints < stop)
        peak = np.argmax(rms[mask])
        theta0 = position[lo - 1] if lo else math.radians(c.setup["angle_deg"])
        parts.append(
            dict(
                windows=int(mask.sum()),
                rms=float(rms[mask][peak]),
                end_tick=int(endpoints[mask][peak]),
                peak=float(max(abs(error[max(START, lo) : stop]))),
                phase=float(max(trace["phase"][lo:stop])),
                travel_deg=float(math.degrees(position[stop - 1] - theta0) * c.direction),
                winding_c=float(trace["winding"][stop - 1]),
            )
        )
    return dict(periods=parts, first_violation_tick=int(min(first)) if len(first) else None)


def prefix(c, z):
    if c.plant_j_kg_m2 != PLAN["fixed"]["control_j_kg_m2"]:
        return None
    parent = BASE[c.parent]["arrays"]
    check(len(parent) == 73 and parent.keys() == z.keys(), "raw channels")
    part = {k: v[: parent[k][1]] for k, v in z.items()}
    fingerprints = raw_hashes(part)
    return sorted(k for k, v in fingerprints.items() if v != parent[k])


def init(table, paths, folder, raw):
    global worker
    worker = (MapCheck(ROOT / "plant.json.gz", CFG), folder, raw, table, paths, {})


def run(c):
    grid, folder, raw, table, paths, benches = worker
    j = c.plant_j_kg_m2
    if j not in benches:
        benches[j] = Bench(ROOT, table, paths[j])
    bench = benches[j]
    z = bench.run(c)
    row, trace = audit(c, z, grid, bench.tuning[c.direction][1])
    row.update(periods(c, trace))
    row.update(parent=c.parent, prefix_differences=prefix(c, z), arrays=raw_hashes(z))
    name = c.key + ".npz"
    np.savez_compressed(folder / name, **trace)
    row.update(trace=name, sha256=sha(folder / name))
    if raw:
        np.savez_compressed(folder / (c.key + "-full.npz"), **z)
    write(folder / (c.key + ".json"), row)
    print(
        c.key,
        row["passed"],
        round(row["worst_rms_rad_s"], 6),
        row["first_violation_tick"],
        row["prefix_differences"],
        flush=True,
    )
    return row


def execute(folder, cells, jobs, raw, portable):
    folder.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=folder.parent) as d:
        table = prepare_input(ROOT, Path(d))
        paths = {}
        for j in sorted({c.plant_j_kg_m2 for c in cells}):
            dest = Path(d) / str(j)
            dest.mkdir()
            paths[j] = compile_step(dest, j)
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=init, initargs=(table, paths, folder, raw)
        ) as pool:
            rows = list(pool.map(run, cells))
    result = dict(
        schema=PLAN["schema"],
        evidence_level=PLAN["evidence_level"],
        contract=sha(CONTRACT),
        cases=rows,
        grid_pass=len(rows) == 24 and all(r["passed"] for r in rows),
    )
    write(folder / "report.json", result)
    if not portable:
        check(not any(r["prefix_differences"] for r in rows), "nominal prefix changed")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--jobs", type=int, default=1)
    cli.add_argument("--full", action="store_true")
    cli.add_argument("--portable", action="store_true")
    cli.add_argument("--cell", action="append")
    a = cli.parse_args()
    cells = trials()
    if a.cell:
        cells = [c for c in cells if c.key in a.cell]
        check(len(cells) == len(a.cell), "invalid selection")
    execute(a.folder.resolve(), cells, a.jobs, a.full, a.portable)
