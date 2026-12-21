"""Verify pinned ZIPs and expose native FE meshes, snapshots and dq grids to file://."""

import base64
import csv
import hashlib
import io
import json
import re
import zlib
from pathlib import Path
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT / "outputs/workbench"
OUT = ROOT / "outputs/workbench-analysis/fields"
SOURCES = json.loads((HERE / "sources.json").read_text("utf8"))
STAT = "p7-simulation-evidence"
FINE_MESH = "p7-stator-thermal/mesh-2/forward-base/base/field-snapshots.npz"
PLATES = ["p7-fea-baseline", "p7-layered", "p7-contact", "p7-transient"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source(name):
    path = CACHE / (name + ".zip")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    require(h.hexdigest() == SOURCES[name]["sha256"], f"Digest mismatch: {name}")
    return ZipFile(path)


def blob(arr):
    return base64.b64encode(arr.tobytes(order="C")).decode("ascii")


def external(payload):
    # Content addressing lets identical meshes be shared without rounding coordinates.
    body = json.dumps(payload, separators=(",", ":"))
    key = hashlib.sha256(body.encode()).hexdigest()[:24]
    file = OUT / f"{key}.js"
    script = "document.currentScript.data=" + body + ";\n"
    if not file.exists() or file.read_text("ascii") != script:
        file.write_text(script, "ascii")
    return key


def mesh(xy, triangles):
    require(xy.ndim == 2 and xy.shape[1] == 2 and np.isfinite(xy).all(), "Invalid XY")
    require(triangles.ndim == 2 and triangles.shape[1] == 3, "Invalid cells")
    require(
        triangles.dtype.kind in "iu" and triangles.min() >= 0 and triangles.max() < len(xy),
        "Invalid connectivity",
    )
    a, b, c = xy[triangles].transpose(1, 0, 2)
    u, v = b - a, c - a
    require(np.all(np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) > 0), "Degenerate triangle")
    return dict(
        mesh=external({"xy": blob(xy.astype("<f8")), "tri": blob(triangles.astype("<u4"))}),
        nodes=len(xy),
        cells=len(triangles),
    )


def field(entry, name, values, on_cells=False):
    n = entry["cells" if on_cells else "nodes"]
    expected = (len(entry["times"]) or 1, n)
    arr = np.atleast_2d(values)
    require(arr.shape == expected and np.isfinite(arr).all(), f"Invalid {name}: {arr.shape}")
    entry["arrays"][name] = external({"values": blob(arr.astype("<f8"))})


def record(key, path, grid, family, label, times=None):
    if times is not None:
        require(
            times.ndim == 1 and np.isfinite(times).all() and (np.diff(times) > 0).all(),
            "Invalid snapshot times",
        )
    return dict(
        key=key,
        path=path,
        family=family,
        label=label,
        arrays={},
        times=times.tolist() if times is not None else [],
        **grid,
    )


def plates():
    labels = {
        "p7-fea-baseline": "单层平板",
        "p7-layered": "分层平板",
        "p7-contact": "接触热阻",
        "p7-transient": "瞬态平板",
    }
    for key in ["p7-magnetic", *PLATES]:
        archive = "p7-fea-report" if key == "p7-fea-baseline" else key + "-report"
        with source(archive) as z:
            for path in sorted(n for n in z.namelist() if n.endswith("/field.npz")):
                where = path.removesuffix("/field.npz")
                with np.load(io.BytesIO(z.read(path)), allow_pickle=False) as d:
                    grid = mesh(d["points"], d["triangles"])
                    if key == "p7-magnetic":
                        meta = json.loads(z.read(where + "/parameters.json"))
                        mu = meta["mu_right_h_per_m"] / meta["mu_left_h_per_m"]
                        label = f"{where} · I={meta['current_a']:g} A · μ₂/μ₁={mu:g}"
                        e = record(key, path, grid, "magnetic", label)
                        for k in ("b", "h"):
                            for j, axis in enumerate("xy"):
                                field(e, k + axis, d[k][:, j], True)
                        field(e, "az", d["az"])
                        field(e, "jz", d["current_density"], True)
                    else:
                        e = record(
                            key,
                            path,
                            grid,
                            "plate",
                            labels[key] + " · " + where,
                            d["times"] if "times" in d else None,
                        )
                        field(e, "temp", d["temperature_c"])
                        if "exact_c" in d:
                            field(e, "exact", d["exact_c"])
                    yield e


def stators():
    with source(STAT) as z:
        with np.load(io.BytesIO(z.read(FINE_MESH)), allow_pickle=False) as fine:
            common = mesh(fine["points"].T, fine["triangles"].T)
        for path in sorted(z.namelist()):
            if path.startswith("p7-stator-thermal/") and path.endswith("/field-snapshots.npz"):
                with np.load(io.BytesIO(z.read(path)), allow_pickle=False) as d:
                    grid = mesh(d["points"].T, d["triangles"].T)
                    label = "定子 FE · " + "/".join(path.split("/")[1:-1])
                    e = record(STAT, path, grid, "stator", label, d["time_s"])
                    field(e, "rise", d["rise_k"])
                    yield e
            if not re.fullmatch("p7-stator-fast-rom/.+-h[0-9]+[.]npz", path):
                continue
            with np.load(io.BytesIO(z.read(path)), allow_pickle=False) as d:
                case, h = Path(path).stem.rsplit("-h", 1)
                # The fast ROM study and FOM share the original mesh-2 ordering.
                for algo, column in (
                    ("FE", "full_fields"),
                    ("ROM 22", "baseline_fields"),
                    ("ROM 33", "rom_fields"),
                ):
                    label = f"{algo} · {case} · h={h} W/(m²·K)"
                    e = record(STAT, path, common, "stator", label, d["time_s"])
                    e.update(model=algo, case=case, h=float(h), geometry=FINE_MESH)
                    field(e, "rise", d[column])
                    yield e


def maps():
    result = []
    for key, label, path, columns in [
        (
            "p8-interactive-map-report",
            "Baldor · 外部点表",
            "p8-external-input/points.csv",
            ["id_A", "iq_A", "psi_d_Wb", "psi_q_Wb"],
        ),
        *[
            (
                "p7-femm-nonlinear",
                f"FEMM · grid{i} · 0°",
                f"grid{i}-training.csv",
                ["id_a", "iq_a", "lambda_d_wb", "lambda_q_wb", "torque_nm", "dq_torque_nm"],
            )
            for i in (0, 1)
        ],
    ]:
        with source(key if key.endswith("report") else key + "-report") as z:
            rows = list(csv.DictReader(io.StringIO(z.read(path).decode("utf-8-sig"))))
        require(all(float(r.get("angle_deg", 0)) == 0 for r in rows), "Mixed angles")
        samples = [[float(r[k]) for k in columns] for r in rows]
        require(np.isfinite(samples).all(), f"Nonfinite {path}")
        coords = {(r[0], r[1]) for r in samples}
        require(len(coords) == len(samples), f"Duplicate current pair {path}")
        require(
            len({x for x, y in coords}) * len({y for x, y in coords}) == len(samples),
            f"Incomplete mesh {path}",
        )
        result.append(
            dict(
                key=key,
                label=label,
                path=path,
                columns=columns,
                samples=samples,
                split=[r.get("split", "training") for r in rows],
            )
        )
    return result


def embedded_arrays(fields):
    """Portable views. Keep exact Float64 values including coincident contact nodes.

    Large time histories remain lazy. A frame-specific key is never used for
    another time or mesh when moving the standalone HTML away from its cache.
    """
    embedded = {}

    def include(identifier, last_nodes=None, frame=None):
        key = identifier if frame is None else f"{identifier}/{frame}"
        if key in embedded:
            return
        wrapper = (OUT / f"{identifier}.js").read_text("ascii")
        body = wrapper.removeprefix("document.currentScript.data=").rstrip(";\n")
        require(hashlib.sha256(body.encode()).hexdigest()[:24] == identifier, "Bad data ID")
        packed = {}
        for name, val in json.loads(body).items():
            raw = base64.b64decode(val, validate=True)
            if last_nodes is not None:
                raw = raw[-last_nodes * 8 :]
            packed[name] = base64.b64encode(zlib.compress(raw, 9)).decode("ascii")
        embedded[key] = packed

    for item in fields:
        if not item["times"]:
            include(item["mesh"])
            for identifier in item["arrays"].values():
                include(identifier)
        elif item.get("model") and item["case"] == "forward-base" and item["h"] == 20:
            include(item["mesh"])
            include(item["arrays"]["rise"], item["nodes"], len(item["times"]) - 1)
    return embedded


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fields = [*plates(), *stators()]
    data = {"fields": fields, "maps": maps()}
    target = HERE / "data/fields.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        json.dumps(data, allow_nan=False, ensure_ascii=False, separators=(",", ":")), "utf8"
    )
    target.with_name("embedded.json").write_text(
        json.dumps(embedded_arrays(fields), separators=(",", ":")), "ascii"
    )
    print(
        len(fields),
        "FE/ROM datasets,",
        sum(len(m["samples"]) for m in data["maps"]),
        "dq points,",
        len({e["mesh"] for e in fields}),
        "unique meshes",
    )


if __name__ == "__main__":
    main()
