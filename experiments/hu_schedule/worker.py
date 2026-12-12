"""Run only from an isolated, verified copy of the v78 kit."""

import argparse
import json
import os
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
from clock_input import summary, supplied

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "experiments/hu_device"))
from study import check, check_ticks, matrix, sha, v77, write  # noqa: E402

# isort: split
from ports import FIELDS  # noqa: E402

REFERENCE = {
    r["key"]: r for r in json.loads((HERE / "expected/device/report.json").read_bytes())["cases"]
}


def run(c, root, full, expected):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        table = v77.prepare_input(HERE, folder)
        lib = v77.compile_step(folder, c.plant_j_kg_m2)
        v77.init(HERE, table, lib, root, full)
        bench, grid, _, _ = v77.worker
        z = bench.run(c)
        probe = v77.probe_check.validate(c, z, grid)
        row, trace = v77.audit(c, z, grid, bench.tuning[c.direction][1])
        row.update(v77.periods(c, trace))
        tick = v77.tick_record(z, trace)
        row.update(v77.metrics(tick))
        check(
            row["missed_count"] == expected["misses"] and row["ties"] == expected["ties"],
            "schedule mismatch",
        )
        arrays = v77.raw_hashes(z)
        check(len(arrays) == 93, "raw schema")
        ref = REFERENCE[c.key]
        check(set(ref["arrays"]) == set(arrays), "reference schema")
        changed = [k for k, v in ref["arrays"].items() if arrays.get(k) != v]
        row.update(
            original=c.original,
            joint_pass=row["passed"] and row["timing_pass"],
            probe=probe,
            trace=c.key + ".npz",
            baseline_differences=None,
            reference_key=ref["key"],
            arrays={k: v for k, v in arrays.items() if k not in FIELDS},
        )
        # The parent's event mask is specific to its own synthetic schedule. Check
        # external latches above and retain only metrics of actual imported events.
        from check_pairs import validate_record

        validate_record(c, row, trace)
        for k in FIELDS:
            tick[k] = z[k]
        row.update(check_ticks(c.arm, tick))
        row.update(arrays=arrays, parent_differences=changed)
        if not changed:
            check(
                ref["passed"] == row["passed"] and ref["joint_pass"] == row["joint_pass"],
                "parent drift",
            )
        path = root / row["trace"]
        np.savez_compressed(path, **tick)
        row["sha256"] = sha(path)
        if full:
            np.savez_compressed(root / (c.key + "-full.npz"), **z)
        print(
            c.key,
            "misses",
            row["missed_count"],
            "physics",
            row["passed"],
            "timing",
            row["timing_pass"],
            "parent channel differences",
            len(changed),
            flush=True,
        )
        return row


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    cli.add_argument("direction", type=int)
    cli.add_argument("inner")
    cli.add_argument("kit")
    cli.add_argument("adapter")
    cli.add_argument("--full", action="store_true")
    args = cli.parse_args()
    check(os.getcwd() == str(HERE), "isolated working folder")
    tasks = [
        replace(c, profile="external")
        for c in matrix()
        if c.arm == "feedback" and c.direction == args.direction and c.inner == args.inner
    ]
    check(sorted(c.n for c in tasks) == [1, 2], "grid")
    stats = summary(supplied())
    rows = [run(c, args.out, args.full, stats) for c in sorted(tasks, key=lambda c: c.n)]
    write(
        args.out / "result.json",
        dict(
            schema="oeal.hu.clock-input.v1",
            evidence_level="model_simulated",
            input_type="external_schedule_unverified",
            kit_sha256=args.kit,
            adapter_sha256=args.adapter,
            clock_sha256=sha(HERE / "clock.csv"),
            clock=stats,
            cases=rows,
            both_grids_pass=all(r["joint_pass"] for r in rows),
        ),
    )
