"""Acquire the raw native mask records, leaving all field solutions untouched."""

import argparse
import csv
import io
import json
import math
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from archive import HERE, unpack
from harmonics import parse_log, read
from native import ORIGIN, POINTS, digest, require, solution_header

REGISTRATION = "e46fcdd2a1b3c40b8257e7c159d5f3a53df22b9f"
NODES, ELEMENTS = 19715, 37930
READINGS = 7
CODES = ("regional", "uniform", "element")
SIZE = 8 * (READINGS + 4 * NODES)


def originals(sweep):
    records = list(csv.DictReader(io.StringIO(read(sweep / "runs.csv").decode("ascii"))))
    require(len(records) == POINTS, "incomplete original sweep")
    for i, row in enumerate(records):
        log = read(sweep / f"{i:03d}.log")
        require(
            row["index"] == str(i)
            and float(row["solved_angle_deg"]) == ORIGIN + i / 2
            and digest(log) == row["log_sha256"],
            "original index",
        )
        yield i, row["solution_sha256"], parse_log(log, i).block


def original(path, i, expected):
    raw = read(path)
    require(digest(raw) == expected, "wrong field solution")
    require(solution_header(raw) == ORIGIN + i / 2, "wrong mechanical angle")
    return raw


def check_frame(frame, lua_value):
    require(len(frame) == SIZE, "probe output size")
    values = struct.unpack_from("<7d", frame)
    require(all(map(math.isfinite, values)), "non-finite native torque")
    require(max(abs(values[k] - lua_value) for k in (0, 2)) <= 1e-10, "native vs Lua")
    return values


def run(probe, solutions, dest):
    require(sys.byteorder == "little", "probe must emit little-endian binary64")
    executable = probe.resolve(strict=True)
    origin = {
        "registration": REGISTRATION,
        "probe_sha256": digest(read(executable)),
        "source_sha256": digest(read(HERE / "mask_probe.cpp")),
        "producer_sha256": digest(read(Path(__file__))),
    }
    dest.mkdir(exist_ok=False)
    (dest / "origin.json").write_text(json.dumps(origin, indent=2) + "\n", encoding="ascii")
    with tempfile.TemporaryDirectory() as directory:
        sweep = Path(directory)
        unpack(sweep)
        for i, expected, lua_value in originals(sweep):
            path = solutions / f"{i:03d}.ans"
            raw = original(path, i, expected)
            with tempfile.TemporaryDirectory() as tmp:
                trial = Path(tmp)
                (trial / "trial.ans").write_bytes(raw)
                subprocess.run([str(executable), "trial.ans"], cwd=trial, check=True, timeout=300)
                require(read(trial / "trial.ans") == raw, "postprocessor changed field")
                frame = read(trial / "mask.bin")
            check_frame(frame, lua_value)
            with (dest / f"{i:03d}.bin").open("xb") as stream:
                stream.write(frame)
            print(i, digest(frame), flush=True)
    require(digest(read(executable)) == origin["probe_sha256"], "probe changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("solutions", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    run(args.probe, args.solutions, args.destination)
