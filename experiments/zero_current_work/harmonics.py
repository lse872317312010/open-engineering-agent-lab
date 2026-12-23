"""Verify gap harmonics and the isolated postprocessing controls."""

import csv
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from native import SCALE_POINTS, digest, require
from scale import postprocess

LENGTH_M = 0.05
RADIUS = 2.735  # Number in the solution record. Not a claim of physical metres.


@dataclass(frozen=True)
class Reading:
    block: float
    gap: float
    mesh: tuple[int, int, int]
    coefficients: tuple
    harmonic_gap: float


def is_sha(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def parse_log(raw, index, *, radius=RADIUS):
    lines = [r for r in raw.decode("ascii").splitlines() if r.startswith("OEAL_")]
    require(len(lines) == 259 and lines[0].startswith("OEAL_ZERO "), "reading count or type")
    row = list(map(float, lines[0].split()[1:]))
    require(len(row) == 11 and all(map(math.isfinite, row)), "invalid fields")
    angle, ia, ib, ic, block, gap, depth, hz, harmonics, nodes, cells = row
    require(angle == 22.5 + index / 2, "wrong rotor angle")
    require(ia == ib == ic == 0, "nonzero phase current")
    require(depth == 1 and hz == 0, "expected 1 m static planar problem")
    require(
        harmonics == 258 and all(x > 0 and x.is_integer() for x in (nodes, cells)), "mesh metadata"
    )
    coeffs = []
    for n, line in enumerate(lines[1:], start=1):
        tag, rank, *fields = line.split()
        require(tag == "OEAL_H" and rank == str(n), "harmonic order")
        values = tuple(map(float, fields))
        require(len(values) == 4 and all(map(math.isfinite, values)), "invalid harmonic")
        coeffs.append(values)
    # Integral around the circle of radial times tangential field, by orthogonality.
    shear = math.fsum(rc * tc + rs * ts for rc, rs, tc, ts in coeffs)
    torque = (radius**2 * LENGTH_M / 4e-7) * shear
    require(abs(torque - gap * LENGTH_M / depth) <= 1e-10, "gap torque vs harmonics")
    return Reading(
        block * LENGTH_M / depth,
        gap * LENGTH_M / depth,
        (int(harmonics), int(nodes), int(cells)),
        tuple(coeffs),
        torque,
    )


def read(path: Path):
    require(path.is_file() and not path.is_symlink(), f"not a regular file: {path.name}")
    return path.read_bytes()


def check_header(row, index):
    original, modified = row["original"], row["modified"]
    before = original.split()
    require(len(before) == 11 and all(math.isfinite(float(x)) for x in before), "gap header")
    values = list(map(float, before))
    require(
        values[:3] == [0, 22.5 + index / 2, 0] and values[5:9] == [360, 0, 0, 516],
        "air gap position",
    )
    require(
        abs(values[3] - 2.7183333333333333) < 1e-13 and abs(values[4] - 2.751666666666667) < 1e-13,
        "air gap edges",
    )
    text = original
    for old in before[3:5]:
        require(text.count(old) == 1, "duplicate radius")
        text = text.replace(old, format(float(old) / 100, ".17g"))
    require(text == modified, "changed more than the two radii")


def check_scale(root, readings):
    folder = root / "scale"
    files = {f"{i:03d}-{case}.log" for case in ("original", "modified") for i in SCALE_POINTS}
    require(
        not folder.is_symlink() and {p.name for p in folder.iterdir()} == files | {"index.json"},
        "unregistered controls",
    )
    raw = read(folder / "index.json")
    controls = json.loads(raw)
    require(raw == (json.dumps(controls, indent=2, allow_nan=False) + "\n").encode(), "scale index")
    with (root / "runs.csv").open(encoding="ascii", newline="") as f:
        solutions = list(csv.DictReader(f))
    out = []
    for i, row in zip(SCALE_POINTS, controls, strict=True):
        require(
            set(row)
            == {
                "index",
                "original",
                "modified",
                "solution_sha256",
                "modified_sha256",
                "geometry_sha256",
                "script_sha256",
                "original_log_sha256",
                "modified_log_sha256",
            },
            "control fields",
        )
        require(type(row["index"]) is int and i == row["index"], "control order")
        require(
            row["solution_sha256"] == solutions[i]["solution_sha256"]
            and row["script_sha256"] == digest(postprocess(i))
            and row["solution_sha256"] != row["modified_sha256"]
            and is_sha(row["geometry_sha256"])
            and is_sha(row["modified_sha256"]),
            "control identity",
        )
        check_header(row, i)
        logs = {}
        for case in ("original", "modified"):
            raw_log = read(folder / f"{i:03d}-{case}.log")
            require(digest(raw_log) == row[case + "_log_sha256"], "control log changed")
            logs[case] = raw_log
        base = parse_log(logs["original"], i)
        require(base == readings[i], "source read-back disagrees with sweep")
        changed = parse_log(logs["modified"], i, radius=RADIUS / 100)
        require(changed.mesh == base.mesh, "mesh change")
        diff = max(
            abs(x - y / 100)
            for a, b in zip(base.coefficients, changed.coefficients, strict=True)
            for x, y in zip(a, b, strict=True)
        )
        block = abs(changed.block - base.block)
        gap = abs(changed.gap - base.gap)
        out.append(
            dict(
                mechanical_deg=i / 2,
                field_normalized_peak_abs=diff,
                block_abs_diff_nm=block,
                gap_abs_diff_nm=gap,
                scale_cancels=max(diff, block, gap) <= 1e-10,
            )
        )
    return dict(index_sha256=digest(raw), controls=out)
