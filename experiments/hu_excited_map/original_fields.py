"""Inventory old magnetic solutions without modifying or re-solving any historical file."""

import argparse
from pathlib import Path

from map_records import close, excitation, solver_log
from map_scope import PROGRAM, REF, check, dump, legacy, pinned, points, read, sha


def collect(source):
    pinned(source / "plant/plant.json", PROGRAM["calibrated_sha256"])
    cases = []
    for point in points():
        prior = legacy().get(point.coord)
        if not prior:
            continue
        folder = source / prior["folder"]
        pinned(folder / "motor.fem", REF["grids"][0])
        pinned(folder / "query.lua", prior["query_sha256"])
        pinned(folder / "last-solver.log", prior["log_sha256"])
        fem = (folder / "trial.fem").read_bytes()
        current = excitation(point, (folder / "query.lua").read_bytes(), fem)
        x, _ = solver_log((folder / "last-solver.log").read_bytes())
        close(x[:3], current, "phase current")
        with (folder / "trial.ans").open("rb") as f:
            header = fem + b"[Solution]\n"
            check(f.read(len(header)) == header, "historical FEM and ANS disagree")
        cases.append(
            dict(
                key=point.key,
                folder=prior["folder"],
                fem=sha(folder / "trial.fem"),
                solution=sha(folder / "trial.ans"),
            )
        )
    check(len(cases) == 819, "source coverage")
    return dict(schema="oeal.hu.original-map.v1", table=PROGRAM["calibrated_sha256"], cases=cases)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    records = collect(a.source)
    if a.check:
        check(read(a.output) == records, "different solutions")
    else:
        with a.output.open("xb") as f:
            f.write(dump(records))
    print(len(records["cases"]), "old native fields", sha(a.output))
