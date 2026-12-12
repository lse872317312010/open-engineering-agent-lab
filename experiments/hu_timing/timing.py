"""Run controlled timing interventions in the extended v76 replay kit."""

import argparse
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "hu_turns"))
from turns import (  # noqa: E402
    CFG,
    Bench,
    MapCheck,
    Trial,
    audit,
    check,
    compile_step,
    periods,
    prepare_input,
    raw_hashes,
    read,
    sha,
    trials,
    write,
)

# isort: split
import probe_check  # noqa: E402
from clock_check import COUNT  # noqa: E402

CONTRACT = HERE / "contract.json"
PLAN = read(CONTRACT)
PARENT = ROOT / "expected/turns/report.json"
check(sha(PARENT) == PLAN["parent_report_sha256"], "parent digest")
BASE = {r["key"]: r for r in read(PARENT)["cases"] if r["plant_j_kg_m2"] == 0.002}
PROFILES = tuple(PLAN["profiles"])
CLOCK_KEYS = ("jitter_ns", "release_ns", "compute_ns", "missed", "slack_ns", "adc_time_ns")
ADC_KEYS = ("adc_a", "adc_b", "adc_bus", "probe_ia", "probe_ib", "probe_bus")
DRIVE_KEYS = set(
    "speed phase id iq ref bus torque theta ff winding u1a u1b u1c u2a u2b u2c".split()
)


@dataclass(frozen=True)
class Run(Trial):
    profile: str

    @property
    def original(self):
        return super().key

    @property
    def key(self):
        return self.profile + "-" + self.original


def matrix():
    configs = [Run(**asdict(t), profile=p) for t in trials() if t.key in BASE for p in PROFILES]
    check(len(configs) == len({c.key for c in configs}) == 40, "timing matrix")
    # An anchor, a miss and the early rescue all run before starting the next group.
    return configs


def init(sources, table, lib, output, full):
    global worker
    worker = Bench(sources, table, lib), MapCheck(sources / "plant.json.gz", CFG), output, full


def tick_record(z, trace):
    record = dict(trace)
    for name in CLOCK_KEYS + ADC_KEYS:
        record[name] = z[name]
    for p in "abc":
        record["latch_" + p] = z["compare_" + p][1::2].astype("<u2")
    record["owner"] = z["word_tick"][1::2]
    record["slot"] = z["word_slot"][1::2].astype("u1")
    return record


def metrics(z):
    late = z["missed"].astype(bool)
    idx = np.flatnonzero(late)
    changed = np.logical_or.reduce([z["u1" + p] != z["latch_" + p] for p in "abc"])
    gap = z["slack_ns"]
    ref = np.repeat(z["ref"], 20)
    err = np.hypot(z["id"], z["iq"] - ref)
    end = np.where(late, np.arange(COUNT), -COUNT)
    # Include each affected endpoint once, even in overlapping four-tick bursts.
    mask = np.arange(COUNT) - np.maximum.accumulate(end) < 5
    return dict(
        missed_count=len(idx),
        changed_count=int(changed.sum()),
        first_miss=int(idx[0]) if len(idx) else None,
        ties=int((gap == 0).sum()),
        min_slack_ns=int(gap.min()),
        min_adc_margin_ns=int(
            np.min(np.arange(1, COUNT) * 50000 + z["release_ns"][1:] - z["adc_time_ns"][1:] - 2500)
        ),
        max_error_a=float(err.max()),
        affected_ticks=int(mask.sum()),
        affected_rms_a=float(np.sqrt(np.mean(err[mask] ** 2))) if mask.any() else None,
        timing_pass=not late.any(),
    )


def task(c):
    bench, grid, out, full = worker
    z = bench.run(c)
    probe = probe_check.validate(c, z, grid)
    row, trace = audit(c, z, grid, bench.tuning[c.direction][1])
    row.update(periods(c, trace))
    record = tick_record(z, trace)
    row.update(metrics(record))
    row["joint_pass"] = row["timing_pass"] and row["passed"]
    arrays = raw_hashes(z)
    ref = BASE[c.original]["arrays"]
    check(len(arrays) == 87 and len(ref) == 73 and ref.keys() <= arrays.keys(), "trace schema")
    differences = (
        sorted(k for k, v in ref.items() if arrays[k] != v) if c.profile == "fixed" else None
    )
    name = c.key + ".npz"
    np.savez_compressed(out / name, **record)
    row.update(
        original=c.original,
        arrays=arrays,
        probe=probe,
        trace=name,
        sha256=sha(out / name),
        baseline_differences=differences,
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
        "rms",
        round(row["worst_rms_rad_s"], 6),
        "anchor",
        differences,
        flush=True,
    )
    return row


def run(folder, selected, jobs, full, portable):
    folder.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        table = prepare_input(ROOT, Path(tmp))
        lib = compile_step(Path(tmp), 0.002)
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=init, initargs=(ROOT, table, lib, folder, full)
        ) as pool:
            futures = [pool.submit(task, c) for c in selected]
            try:
                rows = [f.result() for f in futures]
            except Exception:
                for f in futures:
                    f.cancel()
                raise
    report = dict(
        schema=PLAN["schema"],
        evidence_level=PLAN["evidence_level"],
        contract=sha(CONTRACT),
        cases=rows,
    )
    write(folder / "report.json", report)
    if not portable:
        check(not any(r["baseline_differences"] for r in rows), "parent mismatch")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--jobs", type=int, default=1)
    cli.add_argument("--cell", action="append")
    cli.add_argument("--full", action="store_true")
    cli.add_argument("--portable", action="store_true")
    args = cli.parse_args()
    selected = matrix()
    if args.cell:
        selected = [c for c in selected if c.key in args.cell]
        check(len(args.cell) == len(selected), "unknown or duplicate key")
    run(args.folder.resolve(), selected, args.jobs, args.full, args.portable)
