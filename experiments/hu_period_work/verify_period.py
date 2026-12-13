"""Verify the field matrix against its archived inputs, ANS records and postprocessor output."""

import argparse
from pathlib import Path

from material_coverage import coverage
from period_records import audit_post
from period_scope import ENGINE, HERE, pinned, read, require
from review_period import match, reconstruct, review, show

EVIDENCE = HERE / "evidence"
LOCK = "9c74e735442a8dded3046fa5ac69db31ed3143dbc49f52fbf3fe7fb5bd492723"


def inventory():
    p = HERE / "fingerprints.json"
    pinned(p, LOCK)
    return read(p)


def archived(folder=EVIDENCE, solver=None):
    expected = inventory()
    for name, value in expected.items():
        pinned(folder / name, value["sha256"])
        require((folder / name).stat().st_size == value["bytes"], "length " + name)
    out, rows = review(folder, solver=solver, check=True)
    require(out["pinned_solver"], "unregistered solver")
    audit_post(folder / "post", rows)
    coverage(folder, solver=solver, check=True)
    require(out["results"]["retained"] == 9, "three retained field answers per mesh")
    return out, rows


def replay(folder, solver=None):
    """Compare a new, full cold scan without assuming byte-identical ZIP compression."""
    for name in ("manifest.json", "report.json"):
        pinned(EVIDENCE / name, inventory()[name]["sha256"])
    ref = read(EVIDENCE / "manifest.json")
    if any((folder / k).exists() for k in ("report.json", "curves.csv")):
        out, rows = review(folder, solver=solver, check=True)
    else:
        out, rows = reconstruct(folder, solver=solver)
    if any((folder / k).exists() for k in ("material", "coverage.json")):
        pinned(EVIDENCE / "coverage.json", inventory()["coverage.json"]["sha256"])
        measured = coverage(folder, solver=solver, check=True)
        match(measured["results"], read(EVIDENCE / "coverage.json")["results"], "area")
    require(out["solver_sha256"] == ENGINE["solver_sha256"], "different build for cold replay")
    h = read(folder / "manifest.json")
    for expected, actual in zip(ref["rows"], h["rows"], strict=True):
        keys = ("key", "index", "grid", "answer_sha256", "elements", "observation", "files")
        for k in keys:
            match(expected[k], actual[k], f"{expected['key']}.{k}")
    for k, v in read(EVIDENCE / "report.json")["results"].items():
        if k != "retained":
            match(v, out["results"][k], k)
    return out, rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--solver", type=Path, help="reopen every retained solution with the pinned binary"
    )
    select = p.add_mutually_exclusive_group()
    select.add_argument(
        "--evidence", type=Path, help="custom directory containing the registered archive"
    )
    select.add_argument("--replay", type=Path, help="verify a full new run")
    a = p.parse_args()
    out, _ = replay(a.replay, a.solver) if a.replay else archived(a.evidence or EVIDENCE, a.solver)
    show(out)
    print("Verified field evidence. Engineering failures remain in the report.")
