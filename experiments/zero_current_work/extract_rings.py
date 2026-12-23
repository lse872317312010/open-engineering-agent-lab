"""Read the two physical boundary rings directly from saved static FEMM solutions."""

import argparse
import csv
import math
from pathlib import Path

import numpy as np
from harmonics import read
from native import ORIGIN, POINTS, digest, require, solution_header

COUNT = 516
RADII_M = (0.027183333333333333, 0.027516666666666667)
BYTES_PER_ANGLE = 2 * COUNT * 8


def circle(nodes, indices, radius):
    require(len(indices) == len(set(indices)) == COUNT, "duplicate or missing ring node")
    values = np.full(COUNT, np.nan, dtype="<f8")
    for index in indices:
        require(0 <= index < len(nodes), "node index")
        x, y, az, _ = map(float, nodes[index].split())
        require(abs(math.hypot(x, y) - radius) < 1e-13, "radius in meters")
        position = math.atan2(y, x) * COUNT / math.tau
        place = round(position)
        require(abs(position - place) < 1e-10 and math.isfinite(az), "off-grid node or field")
        require(math.isnan(values[place % COUNT]), "repeated vertex angle")
        values[place % COUNT] = az
    require(np.isfinite(values).all(), "incomplete boundary data")
    return values.tobytes()


def extract(model, solved, index):
    angle = ORIGIN + index / 2
    require(solution_header(solved) == angle, "solution angle")
    marker = b"[Solution]\n"
    require(solved.startswith(model + marker) and solved.count(marker) == 1, "model not paired")
    data = solved[len(model) + len(marker) :].splitlines()
    n = int(data[0])
    nodes = data[1 : n + 1]
    require(n == len(nodes) and n > 2 * COUNT and data.count(b"bc_ag2") == 1, "answer layout")
    pos = data.index(b"bc_ag2")
    gap = list(map(float, data[pos + 1].split()))
    require(
        len(gap) == 11
        and all(map(math.isfinite, gap))
        and gap[:3] == [0, angle, 0]
        and gap[5:9] == [360, 0, 0, COUNT],
        "sliding boundary",
    )
    rows = data[pos + 2 :]
    require(len(rows) == COUNT + 1 and rows[0] == rows[-1], "ring closure")
    edges = []
    for row in rows[:-1]:
        terms = row.split()
        require(
            len(terms) == 8 and list(map(float, terms[1::2])) == [1] * 4, "expected periodic nodes"
        )
        edges.append(tuple(map(int, terms[::2])))
    inner, inner_after, outer, outer_after = zip(*edges, strict=True)
    require(
        inner_after == inner[1:] + inner[:1] and outer_after == outer[1:] + outer[:1],
        "connectivity",
    )
    require(set(inner).isdisjoint(outer), "overlapping rings")
    return circle(nodes, inner, RADII_M[0]) + circle(nodes, outer, RADII_M[1])


def entries(sweep):
    with (sweep / "energy/index.csv").open(encoding="ascii", newline="") as src:
        rows = list(csv.DictReader(src))
    require(len(rows) == POINTS, "energy identity")
    return rows


def matched_samples(sweep, directory):
    expected = {f"{i:03d}.{suffix}" for i in range(POINTS) for suffix in ("ans", "fem")}
    require(
        not directory.is_symlink() and {p.name for p in directory.iterdir()} == expected,
        "field file inventory",
    )
    for i, row in enumerate(entries(sweep)):
        model = read(directory / f"{i:03d}.fem")
        solved = read(directory / f"{i:03d}.ans")
        require(
            str(i) == row["index"]
            and digest(model) == row["model_sha256"]
            and digest(solved) == row["solution_sha256"],
            "original field identity",
        )
        yield extract(model, solved, i)


def write_rings(sweep, solutions, destination):
    from annulus import review
    from verify import check

    check(sweep)
    destination.mkdir(parents=True, exist_ok=False)
    with (destination / "rings.bin").open("xb") as buf:
        for part in matched_samples(sweep, solutions):
            require(len(part) == BYTES_PER_ANGLE, "field length")
            buf.write(part)
    review(sweep, destination, publish=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("sweep", "solutions", "destination"):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    write_rings(args.sweep, args.solutions, args.destination)
