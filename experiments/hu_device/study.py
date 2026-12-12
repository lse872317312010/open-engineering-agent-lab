"""Run the registered P6 electrical and thermal port experiment in the expanded kit."""

import argparse
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "hu_timing"))
import timing as v77  # noqa: E402
from ports import FIELDS, check_ticks  # noqa: E402
from timing import check, read, sha, write  # noqa: E402

CONTRACT = HERE / "contract.json"
PLAN = read(CONTRACT)
PARENT = {r["key"]: r for r in read(ROOT / "expected/timing/report.json")["cases"]}


@dataclass(frozen=True)
class Case(v77.Run):
    arm: str

    @property
    def key(self):
        return self.arm + "-" + self.original

    @property
    def source(self):
        return self.profile + "-" + self.original


def matrix():
    cases = [
        Case(**asdict(c), profile=profile[0], arm=p)
        for c in v77.trials()
        if c.key in v77.BASE
        for p, profile in PLAN["profiles"].items()
    ]
    check(len(cases) == len({c.key for c in cases}) == 40, "bridge coverage")
    return cases


def task(c):
    bench, grid, out, full = v77.worker
    z = bench.run(c)
    probe = v77.probe_check.validate(c, z, grid)
    row, trace = v77.audit(c, z, grid, bench.tuning[c.direction][1])
    row.update(v77.periods(c, trace))
    record = v77.tick_record(z, trace)
    for col in FIELDS:
        record[col] = z[col]
    row.update(v77.metrics(record))
    row.update(check_ticks(c.arm, record))
    arrays = v77.raw_hashes(z)
    ref = PARENT[c.source]["arrays"]
    check(
        len(arrays) == 93 and len(ref) == 87 and set(arrays) == set(ref) | set(FIELDS), "channels"
    )
    delta = sorted(k for k, v in ref.items() if arrays[k] != v)
    name = c.key + ".npz"
    np.savez_compressed(out / name, **record)
    row.update(
        original=c.original,
        source=c.source,
        arrays=arrays,
        probe=probe,
        trace=name,
        sha256=sha(out / name),
        baseline_differences=None,
        parent_differences=delta,
        joint_pass=row["timing_pass"] and row["passed"],
    )
    if full:
        np.savez_compressed(out / (c.key + "-full.npz"), **z)
    write(out / (c.key + ".json"), row)
    print(
        c.key,
        "physical",
        row["passed"],
        "missed",
        row["missed_count"],
        "device_J",
        round(row["device_j"], 6),
        "delta",
        len(delta),
        flush=True,
    )
    return row


def run(out, selected, jobs, full, portable):
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        table = v77.prepare_input(ROOT, Path(tmp))
        lib = v77.compile_step(Path(tmp), 0.002)
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=v77.init, initargs=(ROOT, table, lib, out, full)
        ) as pool:
            rows = list(pool.map(task, selected))
    write(
        out / "report.json",
        dict(
            schema=PLAN["schema"],
            evidence_level=PLAN["evidence_level"],
            contract=sha(CONTRACT),
            cases=rows,
        ),
    )
    if not portable:
        check(not any(r["parent_differences"] for r in rows if r["arm"] == "anchor"), "v77 drift")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--jobs", type=int, default=1)
    cli.add_argument("--cell", action="append")
    cli.add_argument("--full", action="store_true")
    cli.add_argument("--portable", action="store_true")
    args = cli.parse_args()
    selected = matrix()
    if args.cell:
        selected = [c for c in selected if c.key in args.cell]
        check(len(args.cell) == len(selected), "unknown or duplicate cell")
    run(args.out.resolve(), selected, args.jobs, args.full, args.portable)
