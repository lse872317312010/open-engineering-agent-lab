"""Rebuild every requested magnetic field using the unmodified P9 slotted-machine driver."""

import argparse
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from map_query import reopen
from map_scope import (
    CONTRACT,
    GRID,
    HERE,
    PROGRAM,
    REF,
    REGISTRATION,
    SOLVER,
    check,
    digest,
    dump,
    load_plant,
    pinned,
    points,
    read,
    read_request,
    sha,
)
from scan_period import raw_answer

FILES = ("trial.fem", "query.lua", "last-solver.log", "read.lua", "read.log")
CODE = ("map_scope.py", "map_query.py", "scan_map.py", "p9-query.lua")


def header(local, solver, keep):
    return dict(
        schema="oeal.hu.excited-raw.v1",
        contract=CONTRACT,
        registration=REGISTRATION,
        solver_sha256=sha(solver),
        model_sha256=REF["grids"][0],
        keep_all=keep,
        local=local,
        source={k: sha(HERE / k) for k in CODE},
    )


def checkpoint(path, point, save):
    obj = read(path / "row.json")
    fields = {"key", "answer_sha256", "files"} | ({"answer_gz"} if save else set())
    check(set(obj) == fields and obj["key"] == point.key, "different checkpoint")
    check(set(obj["files"]) == set(FILES), "incomplete checkpoint")
    for k in FILES:
        pinned(path / k, obj["files"][k])
    if save:
        from period_records import solution_bytes

        solution_bytes(path / "trial.ans.gz", obj)
    return obj


def solve(point, *, solver, driver, model, out, keep):
    target = out / "points" / point.key
    save = keep or point.retain
    if target.exists():
        return checkpoint(target, point, save)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        run = Path(tmp) / "field"
        try:
            job = driver(solver, run, model, GRID)
            sample = job.solve(point.currents, point.theta)
            check(
                job.attempts == 1
                and sample.nodes == PROGRAM["nodes"]
                and sample.elements == PROGRAM["elements"],
                "native mesh changed",
            )
            pinned(run / "motor.fem", REF["grids"][0])
            ans = run / "trial.ans"
            answer = sha(ans)
            fem = sha(run / "trial.fem")
            reopen(run, solver)
            pinned(ans, answer)
            pinned(run / "trial.fem", fem)
            stage = Path(tmp) / "done"
            stage.mkdir()
            for name in FILES:
                (run / name).rename(stage / name)
            row = dict(
                key=point.key,
                answer_sha256=answer,
                files={k: sha(stage / k) for k in FILES},
            )
            if save:
                packed = stage / "trial.ans.gz"
                raw_answer(packed, point.key + ".ans", ans)
                row["answer_gz"] = sha(packed)
            (stage / "row.json").write_bytes(dump(row))
            stage.rename(target)
            return row
        except Exception as error:
            folder = out / "failures" / (point.key + "-" + Path(tmp).name)
            folder.mkdir(parents=True)
            (folder / "error.txt").write_text(str(error))
            for k in FILES:
                for path in (run / k, Path(tmp) / "done" / k):
                    if path.exists():
                        shutil.copyfile(path, folder / k)
            raise


def package(out, rows):
    dst = out / "native.zip"
    tmp = out / "native.tmp"
    with ZipFile(tmp, "w") as archive:
        for row in rows:
            root = out / "points" / row["key"]
            for k in FILES:
                data = (root / k).read_bytes()
                check(digest(data) == row["files"][k], "changed while packing")
                name = row["key"] + "/" + k
                archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=7)
            if "answer_gz" in row:
                path = root / "trial.ans.gz"
                pinned(path, row["answer_gz"])
                folder = out / "answers"
                folder.mkdir(exist_ok=True)
                target = folder / (row["key"] + ".ans.gz")
                if not target.exists():
                    target.hardlink_to(path)
                pinned(target, row["answer_gz"])
    tmp.replace(dst)
    return sha(dst)


def run(out, solver, *, local=None, jobs=1, resume=False, keep=False, other=False):
    plan = points(local)
    check(1 <= jobs <= 8, "invalid number of workers")
    meta = header(local, solver, keep)
    check(
        meta["solver_sha256"] == SOLVER or (local is not None and other),
        "other builds require a local --input and explicit --other-build",
    )
    pending = out / "pending.json"
    if resume:
        check(
            out.is_dir()
            and not (out / "manifest.json").exists()
            and pending.read_bytes() == dump(meta),
            "different or completed scan",
        )
        (out / "points").mkdir(exist_ok=True)
    else:
        out.mkdir(parents=True)
        pending.write_bytes(dump(meta))
        (out / "points").mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)
        field = load_plant(source)
        fn = partial(
            solve,
            driver=field.SlottedXFEMM,
            model=source,
            solver=solver,
            out=out,
            keep=keep,
        )
        records = []
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for start in range(0, len(plan), jobs * 2):
                for row in pool.map(fn, plan[start : start + 2 * jobs]):
                    records.append(row)
                    print(
                        len(records),
                        "/",
                        len(plan),
                        row["key"],
                        row["answer_sha256"],
                        flush=True,
                    )
    archive = package(out, records)
    check(header(local, solver, keep) == meta, "solver or scanner changed during study")
    payload = dump(dict(**meta, native_sha256=archive, rows=records))
    staged = out / "manifest.tmp"
    staged.write_bytes(payload)
    staged.replace(out / "manifest.json")
    print("Complete magnetic scan", len(records), digest(payload), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--solver", type=Path, required=True)
    p.add_argument("--input", type=Path)
    p.add_argument("--jobs", choices=range(1, 9), type=int, default=1)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--keep-all-answers", action="store_true")
    p.add_argument("--other-build", action="store_true")
    a = p.parse_args()
    run(
        a.output.resolve(),
        a.solver.resolve(strict=True),
        local=read_request(a.input) if a.input else None,
        jobs=a.jobs,
        resume=a.resume,
        keep=a.keep_all_answers,
        other=a.other_build,
    )
