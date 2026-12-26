"""Run the four registered radius controls on private copies of the solved fields."""

import argparse
import csv
import json
import math
import subprocess
import tempfile
from pathlib import Path

from native import POINTS, SCALE_POINTS, digest, observations, require, solution_header


def postprocess(index):
    return (
        f'open("trial.fem")\nmi_loadsolution()\ntheta={22.5 + index / 2:.17g}\n' + observations()
    ).encode("ascii")


def radii(raw, index):
    lines = raw.splitlines(keepends=True)
    positions = [k + 1 for k, line in enumerate(lines) if line.strip() == b"bc_ag2"]
    require(len(positions) == 1, "expected one solution gap record")
    pos = positions[0]
    fields = lines[pos].split()
    require(len(fields) == 11, "gap header size")
    x = list(map(float, fields))
    require(all(map(math.isfinite, x)) and x[:3] == [0, 22.5 + index / 2, 0], "gap angle")
    require(x[5:9] == [360, 0, 0, 516], "gap geometry")
    require(
        abs(x[3] - 2.7183333333333333) < 1e-13 and abs(x[4] - 2.751666666666667) < 1e-13,
        "gap radii",
    )
    return lines, pos, fields


def perturb(raw, index):
    lines, pos, fields = radii(raw, index)
    before = lines[pos]
    for old in fields[3:5]:
        require(lines[pos].count(old) == 1, "non-unique radius")
        lines[pos] = lines[pos].replace(old, format(float(old) / 100, ".17g").encode("ascii"))
    changed = b"".join(lines)
    return changed, dict(
        original=before.decode("ascii"),
        modified=lines[pos].decode("ascii"),
        modified_sha256=digest(changed),
    )


def observe(solver, geometry, field, index):
    script = postprocess(index)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "trial.fem").write_bytes(geometry)
        (work / "trial.ans").write_bytes(field)
        (work / "read.lua").write_bytes(script)
        proc = subprocess.run(
            [str(solver), "--quiet", "--lua-script", "read.lua"],
            cwd=work,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=180,
        )
        require((work / "trial.ans").read_bytes() == field, "field changed on read")
        return proc.stdout


def probe(index, solver, solutions, target, expected):
    geometry = (solutions / f"{index:03d}.fem").read_bytes()
    raw = (solutions / f"{index:03d}.ans").read_bytes()
    require(digest(raw) == expected, "wrong original solution")
    altered, detail = perturb(raw, index)
    detail.update(
        index=index,
        solution_sha256=expected,
        geometry_sha256=digest(geometry),
        script_sha256=digest(postprocess(index)),
    )
    for variant, field in (("original", raw), ("modified", altered)):
        log = observe(solver, geometry, field, index)
        path = target / f"{index:03d}-{variant}.log"
        with path.open("xb") as stream:
            stream.write(log)
        detail[variant + "_log_sha256"] = digest(log)
    return detail


def run(root, solutions, solver):
    solver = solver.resolve(strict=True)
    origin = json.loads((root / "origin.json").read_bytes())
    require(digest(solver.read_bytes()) == origin["solver_sha256"], "different postprocessor")
    with (root / "runs.csv").open(encoding="ascii", newline="") as f:
        runs = list(csv.DictReader(f))
    require(len(runs) == POINTS, "complete the sweep first")
    for index, row in enumerate(runs):
        raw = (solutions / f"{index:03d}.ans").read_bytes()
        require(
            row["index"] == str(index) and row["solution_sha256"] == digest(raw),
            "solution identity",
        )
        require(solution_header(raw) == 22.5 + index / 2, "angle")
        radii(raw, index)
    target = root / "scale"
    target.mkdir()
    results = [
        probe(i, solver, solutions, target, runs[i]["solution_sha256"]) for i in SCALE_POINTS
    ]
    with (target / "index.json").open("x", encoding="ascii", newline="\n") as f:
        f.write(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sweep", type=Path)
    cli.add_argument("solutions", type=Path)
    cli.add_argument("solver", type=Path)
    options = cli.parse_args()
    run(options.sweep, options.solutions, options.solver)
