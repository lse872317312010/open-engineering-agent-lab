"""Expose the geometry and material inputs of just the three approved SPMSM_001 templates."""

import argparse
import math
import shlex
from pathlib import Path

from period_scope import ENGINE, dump, models, require

GEOMETRY = "oeal.hu.period-geometry.v1"


def describe(body):
    lines = [s.strip() for s in body.decode("ascii").splitlines()]

    def records(tag):
        prefix = "[" + tag + "]"
        (i,) = [n for n, t in enumerate(lines) if t.startswith(prefix)]
        length = int(lines[i].split("=")[1])
        return [shlex.split(t) for t in lines[i + 1 : i + 1 + length]]

    def attribute(t, key):
        (v,) = (s.split("=", 1)[1].strip() for s in t if s.startswith(key))
        return v.strip('"')

    def section(kind):
        out = []
        for i, s in enumerate(lines):
            if s == "<Begin" + kind + ">":
                out.append(lines[i + 1 : lines.index("<End" + kind + ">", i)])
        return out

    require(
        attribute(lines, "[LengthUnits]") == "meters"
        and attribute(lines, "[ProblemType]") == "planar",
        "planar metric input",
    )
    points = [[float(x) * 1000, float(y) * 1000] for x, y, _, _ in records("NumPoints")]
    segments = [[int(t[0]), int(t[1]), int(t[5])] for t in records("NumSegments")]
    arcs = [
        [int(t[0]), int(t[1]), float(t[2]), int(t[4]), int(t[6])] for t in records("NumArcSegments")
    ]
    for a, b, alpha, _, _ in arcs:
        xa, ya = points[a]
        xb, yb = points[b]
        require(abs(math.hypot(xa, ya) - math.hypot(xb, yb)) < 1e-10, "noncentric arc")
        da = (math.atan2(yb, xb) - math.atan2(ya, xa)) % (2 * math.pi)
        require(abs(math.degrees(da) - alpha) < 1e-9, "arc orientation")
    radii = sorted({round(math.hypot(x, y), 9) for x, y in points})
    require(len(radii) == 8 and abs(radii[5] - radii[2] - 1) < 1e-8, "air gap")
    props = []
    for t in section("Block"):
        n = int(attribute(t, "<BHPoints>"))
        bh = [list(map(float, p.split())) for p in t[-n:]] if n else []
        props.append(
            dict(
                name=attribute(t, "<BlockName>"),
                mu_x=float(attribute(t, "<Mu_x>")),
                mu_y=float(attribute(t, "<Mu_y>")),
                hc_am=float(attribute(t, "<H_c>")),
                sigma_msm=float(attribute(t, "<Sigma>")),
                bh_t_am=bh,
            )
        )
    require(
        len(props) == 10
        and len(props[0]["bh_t_am"]) == 44
        and props[0]["bh_t_am"] == props[2]["bh_t_am"],
        "iron B-H records",
    )
    circuits = [
        dict(
            name=attribute(t, "<CircuitName>"),
            kind=int(attribute(t, "<CircuitType>")),
            current_a=float(attribute(t, "<TotalAmps_re>")),
        )
        for t in section("Circuit")
    ]
    require(
        [c["current_a"] for c in circuits] == ENGINE["phase_a"]
        and all(c["kind"] == 1 for c in circuits),
        "series winding",
    )
    labels = []
    mesh = []
    for row in records("NumBlockLabels"):
        x, y, block, scale, circuit, angle, group, turns, flag, *expr = row
        require(float(angle) == 0 and int(flag) == 0 and len(expr) <= 1, "winding block attributes")
        labels.append(
            dict(
                x_mm=float(x) * 1000,
                y_mm=float(y) * 1000,
                material=int(block) - 1,
                circuit=int(circuit),
                group=int(group),
                turns=int(turns),
                direction=expr[0] if expr else "",
            )
        )
        mesh.append(1000 * float(scale))
    require(len(labels) == 36, "block count")
    for phase in (1, 2, 3):
        turns = [z["turns"] for z in labels if z["circuit"] == phase]
        require(sorted(turns) == [-34] * 4 + [34] * 4, "phase orientation")
    magnets = [z for z in labels if z["material"] == 1]
    require(
        len(magnets) == 8 and [z["direction"] for z in magnets] == ["theta", "theta + 180"] * 4,
        "radial magnetization",
    )
    solver = dict(
        frequency_hz=float(attribute(lines, "[Frequency]")),
        depth_m=float(attribute(lines, "[Depth]")),
        tolerance=float(attribute(lines, "[Precision]")),
        min_deg=float(attribute(lines, "[MinAngle]")),
        origin_deg=float(
            next(
                v.split("=")[1]
                for v in lines
                if v.startswith("<innerangle>") and float(v.split("=")[1]) > 0
            )
        ),
    )
    require(
        solver["origin_deg"] == ENGINE["origin_deg"] and solver["depth_m"] == ENGINE["depth_m"],
        "reference position and depth",
    )
    return dict(
        points_mm=points,
        segments=segments,
        arcs_deg=arcs,
        radii_mm=radii,
        materials=props,
        circuits=circuits,
        labels=labels,
        settings=solver,
    ), mesh


def inventory():
    grids = []
    book = None
    for i, (name, blob) in enumerate(models().items()):
        value, limits = describe(blob)
        if i:
            require(value == book, "geometry, excitation or material changed between grids")
        else:
            book = value
        grids.append(
            dict(
                name=name, sha256=ENGINE["grids"][i], nodes=ENGINE["nodes"][i], block_mesh_mm=limits
            )
        )
    return dict(schema=GEOMETRY, geometry=book, grids=grids, stack_m=ENGINE["stack_m"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    data = inventory()
    a.output.mkdir(parents=True)
    for name, body in models().items():
        (a.output / (name.split("-")[0] + ".fem")).write_bytes(body)
    (a.output / "inputs.json").write_bytes(dump(data))
    print("Copied three original FEM templates and their parameter inventory to", a.output)
