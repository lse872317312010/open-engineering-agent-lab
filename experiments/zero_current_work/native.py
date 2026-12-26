"""Paired zero-current xFEMM readings for the frozen SPMSM_001, no solver changes."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

KIT_SHA = "535cb343cf8c17d1d6cbfe03ad4a8e85be99d5f9e52b0c2631bfae014ac99ff7"
TABLE_SHA = "12d7ca8b0b27bba017a6e02e4bb0bad0ffe0c7d48253f1d727b2ba8958af43b6"
MOTOR_SHA = "7cd5ec4d0306fe3781cfa0bcf10382ad3afcc931134f1b2dddcf1b3118cf8a05"
ORIGIN = 22.5
GROUPS = (*range(20, 29), *range(220, 228))
POINTS = 181
SCALE_POINTS = (0, 1, 90, 180)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def member(raw, filename):
    with ZipFile(io.BytesIO(raw)) as z:
        return z.read(filename)


def inputs(kit):
    data = kit.read_bytes()
    require(digest(data) == KIT_SHA, "wrong #144 kit")
    study = member(data, "experiments/hu_refinement/refinement.zip")
    replay = member(study, "replay.zip")
    plant = gzip.decompress(member(replay, "plant.json.gz"))
    witness = member(replay, "p9-source/benchmarks/assets/p9-tracking-field-witness.zip")
    motor = member(witness, "grid0-open/Femm/SPMSM_001_model.fem")
    require(digest(plant) == TABLE_SHA and digest(motor) == MOTOR_SHA, "input digest")
    rows = json.loads(plant)["points"]
    require(len(rows) == 819, "expected the full map")
    zero = sorted(
        (r["angle_deg"], r["values"][3]) for r in rows if r["id_a"] == 0 and r["iq_a"] == 0
    )
    require([a for a, _ in zero] == list(range(91)), "zero-current angle coverage")
    require(all(math.isfinite(t) for _, t in zero), "invalid table torque")
    return motor, zero


def query(index):
    """Use P9's rotor selection, gap, origin and phase convention for both readings."""
    return f"""open("motor.fem")
theta={ORIGIN + index / 2:.17g}
mi_modifyboundprop("bc_ag2",10,theta)
mi_modifycircprop("Circs0",1,0)
mi_modifycircprop("Circs1",1,0)
mi_modifycircprop("Circs2",1,0)
mi_saveas("trial.fem")
mi_analyze(1)
mi_loadsolution()
{observations()}""".encode("ascii")


def observations():
    rotor = "\n".join(f"mo_groupselectblock({group})" for group in GROUPS)
    return f"""ia=mo_getcircuitproperties("Circs0")
ib=mo_getcircuitproperties("Circs1")
ic=mo_getcircuitproperties("Circs2")
{rotor}
block=mo_blockintegral(22)
mo_clearblock()
nh=mo_getgapharmonics("bc_ag2")
assert(nh==258)
gap=mo_gapintegral("bc_ag2",0)
kind,freq,depth,units=mo_getprobleminfo()
assert(kind==0 and units==1)
write(format("OEAL_ZERO %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %d %d %d\\n",
             theta,ia,ib,ic,block,gap,depth,freq,nh,mo_numnodes(),mo_numelements()))
for n=1,nh do
 ac,as,brc,brs,btc,bts=mo_getgapharmonics("bc_ag2",n)
 write(format("OEAL_H %d %.17g %.17g %.17g %.17g\\n",n,brc,brs,btc,bts))
end
mo_close()
"""


def solution_header(raw):
    """Record the *solved* boundary, units and circuits, independent of the Lua request."""
    start = raw.index(b'<BdryName> = "bc_ag2"')
    boundary = raw[start : raw.index(b"<EndBdry>", start)]
    lines = raw[: raw.index(b"[NumPoints]")].splitlines()

    def values(key, source):
        return [r.partition(b"=")[2].strip() for r in source if r.partition(b"=")[0].strip() == key]

    def one(key, source):
        (result,) = values(key, source)
        return result

    require(raw.count(b'<BdryName> = "bc_ag2"') == 1, "ambiguous gap")
    require(one(b"[LengthUnits]", lines) == b"meters", "length unit")
    require(one(b"[ProblemType]", lines) == b"planar", "problem type")
    require(float(one(b"[Frequency]", lines)) == 0, "frequency")
    require(float(one(b"[Depth]", lines)) == 1, "depth")
    require(
        sorted(values(b"<CircuitName>", lines)) == [b'"Circs0"', b'"Circs1"', b'"Circs2"'],
        "circuit identities",
    )
    for key in (b"<TotalAmps_re>", b"<TotalAmps_im>"):
        require(list(map(float, values(key, lines))) == [0, 0, 0], "circuit excitation")
    require(int(one(b"<BdryType>", boundary.splitlines())) == 6, "gap type")
    require(float(one(b"<outerangle>", boundary.splitlines())) == 0, "rotated stator")
    return float(one(b"<innerangle>", boundary.splitlines()))


def solve(index, motor, solver, output, save=None):
    script = query(index)
    with tempfile.TemporaryDirectory(dir=output) as folder:
        cwd = Path(folder)
        (cwd / "motor.fem").write_bytes(motor)
        (cwd / "query.lua").write_bytes(script)
        run = subprocess.run(
            [str(solver), "--quiet", "--lua-script", "query.lua"],
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=600,
        )
        filename = f"{index:03d}.log"
        (output / filename).write_bytes(run.stdout)
        run.check_returncode()
        answer = cwd / "trial.ans"
        require(answer.is_file() and answer.stat().st_size, f"no solution at {index}")
        raw = answer.read_bytes()
        actual = solution_header(raw)
        require(actual == ORIGIN + index / 2, "solution angle")
        if save is not None:
            (save / f"{index:03d}.ans").write_bytes(raw)
            (save / f"{index:03d}.fem").write_bytes((cwd / "trial.fem").read_bytes())
        return [index, actual, digest(script), digest(run.stdout), digest(raw)]


def generate(kit, solver, output, jobs, save=None):
    motor, zero = inputs(kit)
    solver = solver.resolve(strict=True)
    binary = digest(solver.read_bytes())
    output.mkdir(parents=True, exist_ok=False)
    if save is not None:
        save.mkdir(parents=True, exist_ok=False)
    with (output / "map.csv").open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["mechanical_deg", "map_torque_nm"])
        writer.writerows(zero)
    (output / "origin.json").write_text(
        json.dumps(
            {
                "source_kit_sha256": KIT_SHA,
                "table_sha256": TABLE_SHA,
                "motor_sha256": MOTOR_SHA,
                "solver_sha256": binary,
                "level": "model_simulated",
                "map_csv_sha256": digest((output / "map.csv").read_bytes()),
            },
            indent=2,
        )
        + "\n",
        encoding="ascii",
        newline="\n",
    )
    with (output / "runs.csv").open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            ["index", "solved_angle_deg", "query_sha256", "log_sha256", "solution_sha256"]
        )
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            results = pool.map(lambda i: solve(i, motor, solver, output, save), range(POINTS))
            for row in results:
                writer.writerow(row)
                stream.flush()
    require(digest(solver.read_bytes()) == binary, "solver changed during study")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kit", type=Path)
    cli.add_argument("solver", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    cli.add_argument("--solutions", type=Path, help="save raw .ans and .fem separately")
    args = cli.parse_args()
    generate(args.kit, args.solver, args.output, args.jobs, args.solutions)
