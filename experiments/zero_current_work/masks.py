"""Replay the fixed-field mask contrasts, with optional per-solution byte checks."""

import argparse
import csv
import io
import json
import tempfile
from pathlib import Path

import numpy as np
from archive import HERE, unpack
from harmonics import is_sha, read
from mask_math import MODES, Stress, build_masks, contrasts, field
from measure_masks import (
    ELEMENTS,
    NODES,
    POINTS,
    READINGS,
    REGISTRATION,
    check_frame,
    original,
    originals,
)
from native import digest, require

RECORDS_SHA = "35e248d478c1043853201fab21bb11d40f09d8f987c737f512ea0d4460d7a87b"
FIELDS = {"coordinates", "triangles", "weights", "potentials", "torques", "origin"}


def check_origin(origin):
    require(
        origin.keys() == {"registration", "probe_sha256", "source_sha256", "producer_sha256"}
        and origin["registration"] == REGISTRATION
        and is_sha(origin["probe_sha256"])
        and origin["source_sha256"] == digest(read(HERE / "mask_probe.cpp"))
        and origin["producer_sha256"] == digest(read(HERE / "measure_masks.py")),
        "observer identity",
    )


def package(sweep, solutions, frames, dest):
    raw_origin = read(frames / "origin.json")
    check_origin(json.loads(raw_origin))
    require(
        {p.name for p in frames.iterdir()}
        == {"origin.json"} | {f"{i:03d}.bin" for i in range(POINTS)},
        "frame set",
    )
    readings = []
    potentials = []
    for i, expected, lua in originals(sweep):
        frame = read(frames / f"{i:03d}.bin")
        readings.append(check_frame(frame, lua))
        raw = original(solutions / f"{i:03d}.ans", i, expected)
        xy, cells, az = field(raw)
        if i == 0:
            coordinates, triangles = xy, cells
            weights = np.frombuffer(frame, dtype="<f8", offset=8 * READINGS).reshape(4, NODES)
            modes, _ = build_masks(weights)
            stress = Stress(xy, cells, modes)
        require(
            np.array_equal(xy, coordinates) and np.array_equal(cells, triangles),
            "mesh differs across angles",
        )
        require(frame[8 * READINGS :] == weights.tobytes(), "weight fields changed")
        potentials.append(az[stress.nodes])
    dest.mkdir(exist_ok=False)
    with (dest / "records.npz").open("xb") as stream:
        np.savez_compressed(
            stream,
            coordinates=coordinates,
            triangles=triangles,
            weights=weights,
            potentials=np.array(potentials, dtype="<f8"),
            torques=np.array(readings, dtype="<f8"),
            origin=np.frombuffer(raw_origin, dtype=np.uint8),
        )
    return review(sweep, dest, publish=True)


def calculate(sweep, data, *, solutions=None):
    require(set(data) == FIELDS and len(data) == len(FIELDS), "record fields")
    xy, cells, weights = data["coordinates"], data["triangles"], data["weights"]
    az, torques = data["potentials"], data["torques"]
    require(
        xy.shape == (NODES, 2)
        and xy.dtype == "<f8"
        and cells.shape == (ELEMENTS, 3)
        and cells.dtype == "<i4"
        and weights.dtype == "<f8"
        and az.dtype == "<f8"
        and torques.dtype == "<f8"
        and data["origin"].dtype == "uint8"
        and data["origin"].ndim == 1,
        "record layout",
    )
    origin = json.loads(data["origin"].tobytes())
    check_origin(origin)
    modes, stats = build_masks(weights)
    stress = Stress(xy, cells, modes)
    require(
        az.shape == (POINTS, len(stress.nodes)) and torques.shape == (POINTS, READINGS),
        "angle or node coverage",
    )
    errors = np.zeros(len(MODES))
    baseline = 0.0
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(
        [
            "index",
            "mechanical_deg",
            "solution_sha256",
            "frame_sha256",
            "active_Az_sha256",
            "native_Nm",
            *(m + "_Nm" for m in MODES),
        ]
    )
    for i, expected, lua in originals(sweep):
        if solutions is not None:
            raw = original(solutions / f"{i:03d}.ans", i, expected)
            vertices, labels, potential = field(raw)
            require(
                np.array_equal(vertices, xy)
                and np.array_equal(labels, cells)
                and np.array_equal(potential[stress.nodes], az[i]),
                "retained field values",
            )
        frame = torques[i].tobytes() + weights.tobytes()
        check_frame(frame, lua)
        baseline = max(baseline, abs(torques[i, 0] - lua), abs(torques[i, 2] - lua))
        residual = np.abs(stress.torque(az[i]) - torques[i, 1:])
        require((residual <= 1e-8).all(), f"independent torque at {i}")
        errors = np.maximum(errors, residual)
        writer.writerow(
            [i, i / 2, expected, digest(frame), digest(az[i].tobytes()), *map(float, torques[i])]
        )
    return {
        "observer": origin,
        "angles": POINTS,
        "nodes": NODES,
        "elements": ELEMENTS,
        "active_nodes": len(stress.nodes),
        "active_elements": len(stress.indices),
        "mask_statistics": stats,
        "max_abs_native_vs_lua_Nm": float(baseline),
        "max_abs_independent_vs_native_Nm": dict(zip(MODES, map(float, errors), strict=True)),
        "work_by_step_deg": contrasts(torques),
    }, text.getvalue().encode("ascii")


def review(sweep, directory, *, solutions=None, publish=False, pinned=False):
    raw = read(directory / "records.npz")
    identity = digest(raw)
    if pinned:
        require(identity == RECORDS_SHA, "published mask records changed")
    with np.load(io.BytesIO(raw), allow_pickle=False) as items:
        require(len(items.files) == len(set(items.files)), "duplicate records")
        report, table = calculate(sweep, items, solutions=solutions)
    report["records_sha256"] = identity
    serialized = (json.dumps(report, indent=2, allow_nan=False) + "\n").encode("ascii")
    for name, buf in (("trace.csv", table), ("report.json", serialized)):
        path = directory / name
        if publish:
            with path.open("xb") as out:
                out.write(buf)
        else:
            require(buf == read(path), "changed " + name)
    return report


def published(solutions=None):
    with tempfile.TemporaryDirectory() as tmp:
        sweep = Path(tmp)
        unpack(sweep)
        return review(sweep, HERE / "masks", solutions=solutions, pinned=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solutions", type=Path)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--local", type=Path)
    target.add_argument("--pack", nargs=2, metavar=("FRAMES", "NEW_DIRECTORY"), type=Path)
    args = parser.parse_args()
    if args.pack and not args.solutions:
        parser.error("--pack requires --solutions")
    with tempfile.TemporaryDirectory() as tmp:
        sweep = Path(tmp)
        unpack(sweep)
        if args.pack:
            report = package(sweep, args.solutions, *args.pack)
        else:
            report = review(
                sweep, args.local or HERE / "masks", solutions=args.solutions, pinned=not args.local
            )
        print(json.dumps(report, indent=2, allow_nan=False))
