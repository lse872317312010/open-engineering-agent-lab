"""Extract the two native xFEMM solutions and public motor records from OEAL PR 118.

Only the data files in the two fixed Git blobs are read. The numerical field
witness follows benchmarks/hu_field/field_figure.py in the same pinned tree.
"""

import base64
import gzip
import hashlib
import io
import itertools
import json
import subprocess
import zlib
from pathlib import Path
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REVISION = "328bb082d02153bd6e6d460191e624ae0bd8dd36"
PACKS = {
    "locked": (
        "benchmarks/assets/t3-public-field/replay.zip",
        "302375d3aab22e01a390d466c30529262701f584f4f5040f87303ca4169b3b71",
    ),
    "motion": (
        "experiments/hu_motion/evidence/replay.zip",
        "ad1e9629b3671713382f3043f491b027365850a1de9ad77486111d733eaccf70",
    ),
}
TABLE_SHA = "12d7ca8b0b27bba017a6e02e4bb0bad0ffe0c7d48253f1d727b2ba8958af43b6"
# Clock domains are intentional. Do not align PWM edge times to controller epochs.
CHANNELS = {
    "locked": [
        "field_t_s",
        "field_id_a",
        "field_iq_a",
        "flux_d_wb",
        "flux_q_wb",
        "torque_nm",
        "gap_radial_t",
        "gap_tangent_t",
    ],
    "motion": ["t_s", "id_a", "iq_a", "ref_q_a", "theta_rad", "speed_rad_s", "bus_v"],
    "edge": [
        "edge_end_s",
        "edge_id_a",
        "edge_iq_a",
        "edge_theta_rad",
        "edge_speed_rad_s",
        "edge_torque_nm",
        "edge_br_t",
        "edge_bt_t",
        "edge_tw_c",
        "edge_tc_c",
        "edge_copper_w",
    ],
}
HEADERS = {
    "locked": [
        "time_s",
        "id_a",
        "iq_a",
        "flux_d_wb",
        "flux_q_wb",
        "torque_nm",
        "gap_radial_t",
        "gap_tangent_t",
    ],
    "motion": [
        "time_s",
        "id_a",
        "iq_a",
        "iq_reference_a",
        "rotor_angle_rad",
        "speed_rad_s",
        "bus_v",
    ],
    "edge": [
        "time_s",
        "id_a",
        "iq_a",
        "rotor_angle_rad",
        "speed_rad_s",
        "torque_nm",
        "gap_radial_t",
        "gap_tangent_t",
        "winding_c",
        "case_c",
        "copper_loss_w",
    ],
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def store(assets, **arrays):
    body = {}
    for name, arr in arrays.items():
        kind = "<u4" if name in ("tri", "edges") else "<f8"
        require(np.isfinite(arr).all(), name)
        encoded = arr.astype(kind).tobytes(order="C")
        body[name] = base64.b64encode(zlib.compress(encoded, 9)).decode("ascii")
    key = sha(json.dumps(body, sort_keys=True).encode())[:24]
    assets[key] = body
    return key


def field_solution(archive, kind, assets):
    witness = json.loads(archive.read("expected/native.json"))
    point = json.loads(archive.read("native/field-point.json"))
    solution = archive.read("native/trial.ans")
    require(sha(solution) == point["solution_sha256"] == witness["solution_sha256"], kind)
    require(witness["request"] == point["request"] and point["table_sha256"] == TABLE_SHA, kind)
    head, tail = solution.decode("ascii").split("[Solution]")
    config = dict(
        tuple(v.strip() for v in line.split("=", 1)) for line in head.splitlines() if "=" in line
    )
    require(
        config["[ProblemType]"] == "planar" and config["[LengthUnits]"] == "meters",
        "Expected planar SI",
    )
    lines = iter(tail.strip().splitlines())
    n = int(next(lines))
    nodes = np.array([next(lines).split()[:3] for _ in range(n)], dtype=float)
    m = int(next(lines))
    cells = np.array([next(lines).split()[:4] for _ in range(m)], dtype=int)
    require(
        (n, m) == (point["nodes"], point["elements"]) == (witness["nodes"], witness["elements"]),
        kind,
    )
    tri = cells[:, :3]
    require(tri.min() >= 0 and tri.max() < n and np.abs(nodes[:, :2]).max() <= 0.05 + 1e-13, kind)
    a, b, c = nodes[tri].transpose(1, 0, 2)
    u, v = b - a, c - a
    det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    require(np.abs(det).min() > 1e-16, "Degenerate triangle")
    bx = (u[:, 0] * v[:, 2] - u[:, 2] * v[:, 0]) / det
    by = (u[:, 1] * v[:, 2] - u[:, 2] * v[:, 1]) / det
    peak = float(np.hypot(bx, by).max())
    # Preserve the outside and material/block boundaries. No remeshing.
    edges = {}
    for a, b, c, block in cells:
        for i, j in ((a, b), (b, c), (c, a)):
            pair = (min(i, j), max(i, j))
            if pair not in edges:
                edges[pair] = block
            else:
                edges[pair] = None if edges[pair] == block else -1
    boundaries = np.array([pair for pair, value in edges.items() if value is not None])
    key = store(assets, xy=nodes[:, :2], tri=tri, edges=boundaries, az=nodes[:, 2])
    print(kind, "peak |B| / T", peak, "nodes", n, "elements", m)
    return dict(
        key="spmsm-001",
        family="motor",
        kind=kind,
        path=PACKS[kind][0] + " / native/trial.ans",
        mesh=key,
        arrays={},
        times=[],
        nodes=n,
        cells=m,
        peak_t=peak,
        witness=witness,
    )


def field_map(archive):
    data = gzip.decompress(archive.read("plant.json.gz"))
    require(sha(data) == TABLE_SHA, "Unexpected motor table")
    p = json.loads(data)
    rows = [[s["angle_deg"], s["id_a"], s["iq_a"], *s["values"]] for s in p["points"]]
    expected = itertools.product(range(91), (-0.6, 0, 0.6), (-1.5, 0, 1.5))
    require([tuple(r[:3]) for r in rows] == list(expected), "Invalid angular grid")
    require(np.asarray(rows).shape == (819, 9) and np.isfinite(rows).all(), "Invalid map")
    return dict(
        samples=rows,
        sha256=TABLE_SHA,
        model_sha256=p["model_sha256"],
        electrical_zero_rad=p["electrical_zero_rad"],
        columns=[
            "angle_deg",
            "id_a",
            "iq_a",
            "flux_d_wb",
            "flux_q_wb",
            "flux_0_wb",
            "torque_nm",
            "gap_radial_t",
            "gap_tangent_t",
        ],
    )


def trace(case, kind, data, assets):
    raw = np.stack([data[k] for k in CHANNELS[kind]])
    require((np.diff(raw[0]) > 0).all(), case["trace"])
    return dict(
        file=case["trace"],
        sha256=case["sha256"],
        kind=kind,
        head=HEADERS[kind],
        angle=case.get("angle_deg"),
        scenario=case.get("scenario"),
        controller=case["controller"],
        target_a=case["target_a"],
        n=raw.shape[1],
        refinement=case["refinement"],
        deadtime_ns=case.get("deadtime_ns"),
        group=case.get("group"),
        joint_pass=case["joint_pass"],
        data=store(assets, values=raw),
    )


def port_records(data, kind, witness):
    """Keep controller, half-period and switching clocks separate."""
    groups = {}
    for key in data.files:
        if key.startswith("field_") or key in CHANNELS["locked"][3:]:
            continue
        if key.startswith("edge_"):
            if not witness:
                continue
            clock = "edge_end_s"
        elif kind == "locked":
            clock = "t_s"
        elif key in {
            "half_t_s",
            "word_tick",
            "word_slot",
            "compare_a",
            "compare_b",
            "compare_c",
            "applied_alpha_v",
            "applied_beta_v",
        }:
            clock = "half_t_s"
        else:
            clock = "t_s"
        groups.setdefault(clock, []).append(key)
    records = {}
    for clock, keys in groups.items():
        require((np.diff(data[clock]) > 0).all(), clock)
        values = np.stack([data[key] for key in keys]).astype("<f8")
        require(np.isfinite(values).all(), clock)
        records[clock] = dict(
            keys=keys,
            n=values.shape[1],
            payload=base64.b64encode(zlib.compress(values.tobytes(), 9)).decode("ascii"),
        )
    return records


def main():
    assets = {}
    probes = {}
    model = {"commit": REVISION, "packs": PACKS, "fields": [], "traces": [], "embedded": assets}
    for kind, (path, checksum) in PACKS.items():
        content = subprocess.check_output(["git", "show", REVISION + ":" + path], cwd=ROOT)
        require(sha(content) == checksum, path)
        with ZipFile(io.BytesIO(content)) as archive:
            model["license"] = archive.read("PYLEECAN-LICENSE").decode("utf8")
            grid = field_map(archive)
            if "map" in model:
                require(grid == model["map"], "The two model grids must agree")
            model["map"] = grid
            field = field_solution(archive, kind, assets)
            model["fields"].append(field)
            witness = field["witness"]
            cases = json.loads(archive.read("expected/report.json"))["cases"]
            require(len(cases) == (48 if kind == "locked" else 52), kind)
            require(sum(c["trace"] == witness["trace"] for c in cases) == 1, "Missing witness")
            for case in cases:
                payload = archive.read("expected/" + case["trace"])
                require(sha(payload) == case["sha256"], case["trace"])
                with np.load(io.BytesIO(payload), allow_pickle=False) as data:
                    probes[case["sha256"]] = port_records(
                        data, kind, case["trace"] == witness["trace"]
                    )
                    model["traces"].append(trace(case, kind, data, assets))
                    if case["trace"] != witness["trace"]:
                        continue
                    channel = "locked" if kind == "locked" else "edge"
                    if channel == "edge":
                        model["traces"].append(trace(case, channel, data, assets))
                    i = witness["substep"]
                    for k, expected in zip(
                        CHANNELS[channel][:3], ("t_s", "id_a", "iq_a"), strict=True
                    ):
                        target = (
                            witness["t_s"] if expected == "t_s" else witness["request"][expected]
                        )
                        require(abs(data[k][i] - target) < 1e-13, f"Trace mismatch: {k}")
                    theta = (
                        case["angle_deg"]
                        if kind == "locked"
                        else np.rad2deg(data["edge_theta_rad"][i])
                    )
                    require(abs(theta - witness["request"]["angle_deg"]) < 1e-10, "Angle mismatch")
    model["probes"] = probes
    out = HERE / "data/motor.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(model, separators=(",", ":"), allow_nan=False), "utf8")
    print(
        "Public motor: 100 experiments, one additional edge clock, 819 magnetic points,",
        out.stat().st_size,
        "bytes",
    )


if __name__ == "__main__":
    main()
