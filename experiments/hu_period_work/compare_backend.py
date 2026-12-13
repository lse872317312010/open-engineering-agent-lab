"""Check a second native build on saved ANS files and a separately generated local interval."""

import argparse
from pathlib import Path
from zipfile import ZipFile

from native_store import read_request
from period_records import parse_log, reprocess, solution_bytes
from period_scope import CHECKS, ENGINE, HERE, digest, dump, read, require, sha
from review_period import review
from verify_period import EVIDENCE, archived


def check_native(local_rows, rows):
    lookup = {r["key"]: r for r in rows}
    offsets = []
    for row in local_rows:
        ref = lookup[row["key"]]
        require(
            all(row[k] == ref[k] for k in ("angle_deg", "grid", "nodes", "elements")),
            "grid or angle changed",
        )
        offsets.append(
            dict(
                key=row["key"],
                same_answer=row["solution"] == ref["solution"],
                **{k: row[k] - ref[k] for k in ("stress_nm", "gap_nm", "band_j", "domain_j")},
            )
        )
    require(offsets, "need a separate native interval")
    errors = {
        k: max(abs(r[k]) for r in offsets) for k in ("stress_nm", "gap_nm", "band_j", "domain_j")
    }
    require(
        max(errors[k] for k in ("stress_nm", "gap_nm")) <= CHECKS["prior_torque_nm"],
        "native torque thresholds",
    )
    require(
        max(abs(r["domain_j"] + r["band_j"]) for r in offsets) <= CHECKS["prior_energy_j"],
        "native energy threshold",
    )
    return dict(
        peak=errors, identical_answers=sum(x["same_answer"] for x in offsets), deltas=offsets
    )


def read_again(folder, solver, rows, solver_hash):
    reread = {}
    records = read(folder / "manifest.json")["rows"]
    for r, record in zip(rows, records, strict=True):
        if not r["retained"]:
            continue
        path = folder / "answers" / (r["key"] + ".ans.gz")
        with ZipFile(folder / f"grid{r['grid']}.zip") as z:
            fem = z.read(r["key"] + "/trial.fem")
        body = solution_bytes(path, record)
        task, log = reprocess(solver, record["index"], fem, body, r, comparison_sha=solver_hash)
        reread[r["key"]] = dict(
            script_sha256=digest(task),
            output_sha256=digest(log),
            log=log.decode("ascii"),
            values=parse_log(log, r["grid"], post=True),
        )
    return reread


def compare(solver, folder, local, reference=EVIDENCE):
    backend = sha(solver)
    old, rows = archived(reference)
    actual, points = review(folder, local, check=True)
    require(actual["solver_sha256"] == backend, "different local solver")
    repeated = read_again(reference, solver, rows, backend)
    record = dict(
        schema="oeal.hu.period-backend.v1",
        source=old["manifest_sha256"],
        comparison=actual["manifest_sha256"],
        input=local,
        solver_sha256=backend,
        same_build=backend == ENGINE["solver_sha256"],
        post=repeated,
        cold=check_native(points, rows),
    )
    require(sha(solver) == backend, "solver changed")
    return record


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--solver", type=Path, required=True)
    p.add_argument("--input", type=Path, default=HERE / "request.json")
    p.add_argument("--evidence", type=Path, default=EVIDENCE)
    p.add_argument("--save", type=Path)
    a = p.parse_args()
    r = compare(a.solver, a.folder, read_request(a.input), a.evidence)
    if a.save:
        with a.save.open("xb") as f:
            f.write(dump(r))
    print("Build", r["solver_sha256"], "identical binary", r["same_build"])
    print("Re-opened", len(r["post"]), "ANS files")
    print(
        "New native cases",
        len(r["cold"]["deltas"]),
        "identical ANS",
        r["cold"]["identical_answers"],
    )
    print("Peak differences (SI)", r["cold"]["peak"])
