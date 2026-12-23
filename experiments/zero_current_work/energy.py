"""Postprocess the 181 original solutions, retaining each native energy observation."""

import argparse
import csv
import json
import math
import subprocess
import tempfile
from pathlib import Path

from harmonics import LENGTH_M, read
from native import GROUPS, ORIGIN, POINTS, digest, require, solution_header

REGISTER = "25561fb9da6ce9c771672a783050225762129910"


def query():
    rotor = "\n".join(f"mo_groupselectblock({g})" for g in GROUPS)
    return f"""open("trial.fem")
mi_loadsolution()
kind,freq,depth,units=mo_getprobleminfo()
assert(kind==0 and freq==0 and depth==1 and units==1)
{rotor}
block=mo_blockintegral(22)
mo_clearblock()
gap=mo_gapintegral("bc_ag2",0)
mo_groupselectblock()
area=mo_blockintegral(5)
field=mo_blockintegral(2)
mo_clearblock()
band=mo_gapintegral("bc_ag2",2)
write(format("OEAL_FIELD %.17g %.17g %.17g %.17g %.17g %d %d\\n",
             block,gap,field,band,area,mo_numnodes(),mo_numelements()))
mo_close()
""".encode("ascii")


def observe(solver, files, i, row):
    stem = f"{i:03d}"
    solved = read(files / (stem + ".ans"))
    require(row["index"] == str(i) and digest(solved) == row["solution_sha256"], "not original")
    require(solution_header(solved) == ORIGIN + i / 2, "wrong solved angle")
    model = read(files / (stem + ".fem"))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / "trial.ans").write_bytes(solved)
        (path / "trial.fem").write_bytes(model)
        (path / "energy.lua").write_bytes(query())
        out = subprocess.run(
            [str(solver), "--quiet", "--lua-script", "energy.lua"],
            cwd=path,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=180,
        ).stdout
        require(
            read(path / "trial.ans") == solved and read(path / "trial.fem") == model,
            "postprocessing changed a file",
        )
    return [i, digest(solved), digest(model), digest(out)], out


def run(root, files, solver):
    solver = solver.resolve(strict=True)
    require(
        digest(read(solver)) == json.loads(read(root / "origin.json"))["solver_sha256"],
        "different solver",
    )
    with (root / "runs.csv").open(encoding="ascii", newline="") as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == POINTS, "complete sweep first")
    target = root / "energy"
    target.mkdir()
    with (target / "index.csv").open("x", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["index", "solution_sha256", "model_sha256", "log_sha256"])
        for i, row in enumerate(rows):
            record, out = observe(solver, files, i, row)
            with (target / f"{i:03d}.log").open("xb") as f:
                f.write(out)
            writer.writerow(record)
            stream.flush()


def parse(raw, point):
    (line,) = [s for s in raw.decode("ascii").splitlines() if s.startswith("OEAL_")]
    tag, *values = line.split()
    require(tag == "OEAL_FIELD" and len(values) == 7, "invalid energy reading")
    data = tuple(map(float, values))
    require(all(map(math.isfinite, data)), "nonfinite energy")
    block, gap, field, band, area, nodes, cells = data
    require(block * LENGTH_M == point.block and gap * LENGTH_M == point.gap, "torque drift")
    require((nodes, cells) == point.mesh[1:] and area > 0, "different mesh")
    return field * LENGTH_M, band * LENGTH_M, area


def balance(torque, energy):
    n = len(torque)
    require(n == len(energy) and n >= 2, "grid length")
    step = math.pi / 2 / (n - 1)
    parts = [(x + y) * 0.5 * step for x, y in zip(torque, torque[1:], strict=False)]
    prefix = [math.fsum(parts[:k]) for k in range(n)]
    reverse = math.fsum(
        (torque[k] + torque[k - 1])
        * (math.radians(90 * (k - 1) / (n - 1)) - math.radians(90 * k / (n - 1)))
        / 2
        for k in reversed(range(1, n))
    )
    require(abs(prefix[-1] + reverse) <= 1e-12, "reverse quadrature")
    errors = [work + (value - energy[0]) for work, value in zip(prefix, energy, strict=True)]
    peak = max(range(n), key=lambda i: abs(errors[i]))
    return dict(
        end_j=errors[-1],
        peak_abs_j=abs(errors[peak]),
        angle_at_peak_deg=90 * peak / (n - 1),
        rms_j=math.sqrt(math.fsum(x * x for x in errors) / n),
    )


def audit(root, points):
    from harmonics import is_sha

    folder = root / "energy"
    require(
        {p.name for p in folder.iterdir()}
        == {"index.csv"} | {f"{i:03d}.log" for i in range(POINTS)},
        "energy inventory",
    )
    index = read(folder / "index.csv")
    rows = list(csv.reader(index.decode("ascii").splitlines()))
    require(rows[0] == ["index", "solution_sha256", "model_sha256", "log_sha256"], "energy header")
    with (root / "runs.csv").open(encoding="ascii", newline="") as f:
        originals = list(csv.DictReader(f))
    records = []
    for i, (row, src, point) in enumerate(zip(rows[1:], originals, points, strict=True)):
        raw = read(folder / f"{i:03d}.log")
        require(
            len(row) == 4
            and row[0] == str(i)
            and row[1] == src["solution_sha256"]
            and is_sha(row[2])
            and row[3] == digest(raw),
            "unpaired energy",
        )
        records.append(parse(raw, point))
    require(len(records) == POINTS, "missing fields")
    field, band, areas = zip(*records, strict=True)
    total = [x + y for x, y in zip(field, band, strict=True)]
    grids = {}
    for step, name in ((2, "one_deg"), (1, "half_deg")):
        grids[name] = {
            method: {
                label: balance([getattr(p, method) for p in points[::step]], energy[::step])
                for label, energy in (("blocks", field), ("blocks_plus_band", total))
            }
            for method in ("block", "gap")
        }
    return dict(
        registration=REGISTER,
        script_sha256=digest(query()),
        index_sha256=digest(index),
        area_range_m2=[min(areas), max(areas)],
        delta_blocks_j=field[-1] - field[0],
        delta_band_j=band[-1] - band[0],
        delta_total_j=total[-1] - total[0],
        residuals=grids,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sweep", type=Path)
    cli.add_argument("solutions", type=Path)
    cli.add_argument("solver", type=Path)
    opts = cli.parse_args()
    run(opts.sweep, opts.solutions, opts.solver)
