"""Run the historical P7 field scan on the registered grids or one local interval."""

import argparse
import gzip
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from types import FunctionType
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from period_scope import (
    CONTRACT,
    ENGINE,
    HERE,
    REGISTRATION,
    anchor,
    digest,
    dump,
    identity,
    plan,
    prepare,
    read,
    require,
    sha,
)

RAW = ("query.lua", "trial.fem", "last-solver.log")
GRIDS = ("drive", "original", "refined")


def solver_for(scan, g):
    if g != 0:
        return scan.solve

    # The P7 scanner selects grid1 for an unmodified open-slot run. Use the
    # same driver and script on grid0 without editing another job's globals.
    def coarse(executable, folder, model, grid):
        require(grid == "grid1-open", "P7 mesh branch changed")
        return scan.SlottedXFEMM(executable, folder, model, "grid0-open")

    return FunctionType(scan.solve.__code__, dict(scan.solve.__globals__, SlottedXFEMM=coarse))


def answer_shape(path):
    with path.open(encoding="ascii") as f:
        require(any(line.strip() == "[Solution]" for line in f), "missing ANS solution")
        nodes = int(next(f))
        for _ in range(nodes):
            next(f)
        elements = int(next(f))
    return nodes, elements


def raw_answer(path, name, src):
    with (
        path.open("xb") as stream,
        gzip.GzipFile(filename=name, fileobj=stream, mode="wb", mtime=0, compresslevel=5) as out,
        src.open("rb") as rows,
    ):
        shutil.copyfileobj(rows, out)


def measure(job, *, solvers, model, solver, out, keep):
    g, i = job
    key = identity(g, i)
    target = out / "points" / key
    save = anchor(i) or keep
    if target.exists():
        obj = read(target / "row.json")
        require(
            obj.get("index") == i and obj.get("grid") == g and obj.get("key") == key,
            "wrong checkpoint identity",
        )
        require(
            set(obj["files"]) == set(RAW) and all(sha(target / k) == obj["files"][k] for k in RAW),
            "changed checkpoint",
        )
        if save:
            require(sha(target / "trial.ans.gz") == obj["answer_gz"], "changed answer")
        return obj
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        mode = GRIDS[g]
        angle = i * 0.25
        src = stage / mode / f"{angle:.9f}"
        try:
            obs = solvers[g](model, solver, stage, mode, angle)
            ans = src / "trial.ans"
            n, m = answer_shape(ans)
            require(
                obs["template_sha"] == ENGINE["grids"][g]
                and n == obs["nodes"] == ENGINE["nodes"][g]
                and m > n,
                "physical mesh",
            )
            data = stage / "point"
            data.mkdir()
            for name in RAW:
                shutil.copyfile(src / name, data / name)
            rec = dict(
                key=key,
                grid=g,
                index=i,
                observation=obs,
                files={k: sha(data / k) for k in RAW},
                answer_sha256=sha(ans),
                elements=m,
            )
            if save:
                raw_answer(data / "trial.ans.gz", key + ".ans", ans)
                rec["answer_gz"] = sha(data / "trial.ans.gz")
            (data / "row.json").write_bytes(dump(rec))
            data.rename(target)
            return rec
        except Exception as exc:
            with tempfile.TemporaryDirectory(dir=out) as failed:
                error = Path(failed)
                for k in RAW:
                    if (src / k).is_file():
                        shutil.copyfile(src / k, error / k)
                (error / "error.txt").write_text(str(exc))
                folder = out / "failures"
                folder.mkdir(exist_ok=True)
                error.rename(folder / (key + "-" + error.name))
            raise


def package(out, rows):
    zipped = {}
    for grid in sorted({row["grid"] for row in rows}):
        path = out / f"grid{grid}.zip"
        temp = path.with_suffix(".tmp")
        with ZipFile(temp, "w") as dest:
            for record in rows:
                if record["grid"] != grid:
                    continue
                key = record["key"]
                src = out / "points" / key
                for k in RAW:
                    raw = (src / k).read_bytes()
                    require(digest(raw) == record["files"][k], "raw changed during run")
                    dest.writestr(
                        ZipInfo(f"{key}/{k}"), raw, compress_type=ZIP_DEFLATED, compresslevel=8
                    )
                if "answer_gz" in record:
                    name = key + ".ans.gz"
                    packed = src / "trial.ans.gz"
                    require(sha(packed) == record["answer_gz"], "answer changed during run")
                    folder = out / "answers"
                    folder.mkdir(exist_ok=True)
                    dest_path = folder / name
                    if dest_path.exists():
                        require(sha(dest_path) == record["answer_gz"], "different existing answer")
                    else:
                        dest_path.hardlink_to(packed)
        temp.replace(path)
        zipped[path.name] = sha(path)
    return zipped


def metadata(local, solver, keep):
    return dict(
        schema="oeal.hu.period-raw.v1",
        registration=REGISTRATION,
        contract=CONTRACT,
        local=local,
        solver_sha256=sha(solver),
        keep_all=keep,
        source={k: sha(HERE / k) for k in ("scan_period.py", "period_scope.py")},
    )


def run(out, solver, jobs=1, local=None, keep=False, resume=False, other_build=False):
    tasks = plan(local)
    meta = metadata(local, solver, keep)
    require(
        meta["solver_sha256"] == ENGINE["solver_sha256"] or other_build,
        "different xFEMM build, explicitly use --other-build for a separate comparison",
    )
    if resume:
        require(
            out.is_dir()
            and not (out / "manifest.json").exists()
            and read(out / "pending.json") == meta,
            "different or finished run",
        )
    else:
        out.mkdir(parents=True)
        (out / "pending.json").write_bytes(dump(meta))
        (out / "points").mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp)
        scan = prepare(src)
        solvers = [solver_for(scan, g) for g in range(3)]
        fn = partial(measure, solvers=solvers, model=src, solver=solver, out=out, keep=keep)
        rows = []
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for start in range(0, len(tasks), 2 * jobs):
                for rec in pool.map(fn, tasks[start : start + 2 * jobs]):
                    rows.append(rec)
                    print(len(rows), "/", len(tasks), rec["key"], rec["answer_sha256"], flush=True)
    require(metadata(local, solver, keep) == meta, "solver or producer changed during run")
    zips = package(out, rows)
    payload = dump(dict(**meta, zips=zips, rows=rows))
    (out / "manifest.tmp").write_bytes(payload)
    (out / "manifest.tmp").replace(out / "manifest.json")
    print("Saved", len(rows), "field points", digest(payload), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--solver", type=Path, required=True)
    p.add_argument("--input", type=Path)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--keep-all-answers", action="store_true")
    p.add_argument("--other-build", action="store_true")
    p.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    a = p.parse_args()
    run(
        a.output.resolve(),
        a.solver.resolve(strict=True),
        a.jobs,
        read(a.input) if a.input else None,
        a.keep_all_answers,
        a.resume,
        a.other_build,
    )
