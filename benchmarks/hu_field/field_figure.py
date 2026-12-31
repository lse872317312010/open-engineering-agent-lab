"""Render unsmoothed element flux density from the actual planar FEMM solution (SI units)."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.tri import Triangulation  # noqa: E402


def render(solution, witness, target):
    check = json.loads(witness.read_text())
    if hashlib.sha256(solution.read_bytes()).hexdigest() != check["solution_sha256"]:
        raise ValueError("native solution differs from the trajectory witness")
    with solution.open(encoding="ascii") as stream:
        header = []
        for line in stream:
            if line.strip() == "[Solution]":
                break
            header.append(line)
        keys = dict(line.split("=", 1) for line in header if "=" in line)
        config = {k.strip(): v.strip() for k, v in keys.items()}
        if config["[LengthUnits]"] != "meters" or config["[ProblemType]"] != "planar":
            raise ValueError("figure requires planar SI geometry")
        n = int(next(stream))
        nodes = np.array([next(stream).split()[:3] for _ in range(n)], dtype=float)
        m = int(next(stream))
        cells = np.array([next(stream).split()[:4] for _ in range(m)], dtype=int)
    if (n, m) != (check["nodes"], check["elements"]):
        raise ValueError("native mesh count differs from solver log")
    tri = cells[:, :3]
    v = nodes[tri]
    u, w = v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]
    determinant = u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]
    if np.any(abs(determinant) < 1e-16):
        raise ValueError("degenerate native element")
    density = np.hypot(
        u[:, 2] * w[:, 1] - w[:, 2] * u[:, 1], u[:, 0] * w[:, 2] - w[:, 0] * u[:, 2]
    ) / abs(determinant)
    xy = nodes[:, :2] * 1000
    mesh = Triangulation(xy[:, 0], xy[:, 1], tri)
    fig, ax = plt.subplots(figsize=(6.6, 5.1), layout="constrained")
    image = ax.tripcolor(
        mesh,
        facecolors=density,
        cmap="viridis",
        vmin=0,
        vmax=2.5,
        edgecolors="none",
        rasterized=True,
    )
    # Highlight only boundaries between FEMM material/block groups and the outside boundary.
    edges = {}
    for t, block in zip(tri, cells[:, 3], strict=True):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            pair = (min(a, b), max(a, b))
            if pair in edges:
                previous = edges[pair]
                edges[pair] = None if previous == block else -1
            else:
                edges[pair] = block
    borders = [xy[[a, b]] for (a, b), value in edges.items() if value is not None]
    ax.add_collection(LineCollection(borders, colors="#172c35", linewidths=0.24, alpha=0.48))
    ax.set(aspect="equal", xlabel="x (mm)", ylabel="y (mm)", xlim=(-52, 52), ylim=(-52, 52))
    ax.set_xticks([-50, -25, 0, 25, 50])
    ax.set_yticks([-50, -25, 0, 25, 50])
    for spine in ax.spines.values():
        spine.set_color("#b5c4c7")
    ax.tick_params(labelsize=8, color="#8da2a4")
    colorbar = fig.colorbar(image, ax=ax, shrink=0.84, pad=0.04)
    colorbar.set_label("|B| (T)")
    colorbar.outline.set_edgecolor("#b5c4c7")
    fig.savefig(target, dpi=140, facecolor="white")
    plt.close(fig)
    print(f"{n} nodes, {m} elements, peak |B| {max(density):.6g} T")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for flag in ("solution", "witness", "output"):
        cli.add_argument("--" + flag, type=Path, required=True)
    args = cli.parse_args()
    render(args.solution, args.witness, args.output)
