"""Exploratory area-weighted iron B-H table coverage on the original retained solutions."""

import argparse
import math
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from inventory_model import inventory
from period_records import arrays, manifest, solution_bytes
from period_scope import ENGINE, HERE, anchor, dump, pinned, read, require, sha
from review_period import match

METHOD = "0173060a48b526596a3307837a6e53489da00ef0"
SCOPE = "ca63227635ca98cdcf8f69f666e91c6e8d4cf8d37daaed6a5320ad647402c72f"
LUA = b"""open("trial.fem")
mi_loadsolution()
mo_groupselectblock(20)
rotor=mo_blockintegral(5)
mo_clearblock()
mo_groupselectblock(10)
stator=mo_blockintegral(5)
mo_clearblock()
write(format("IRON %.17g %.17g\\n",rotor,stator))
mo_close()
"""


def element_field(nodes, cells):
    """Solve [dx dy] grad(A) = dA on each P1 triangle; angles and lengths are unscaled."""
    tri = nodes[cells[:, :3]]
    d = tri[:, 1:] - tri[:, 0:1]
    area = 0.5 * np.abs(np.linalg.det(d[:, :, :2]))
    require(np.all(area > 0) and np.all(np.isfinite(d)), "degenerate or non-finite triangle")
    col = np.linalg.solve(d[:, :, :2], d[:, :, 2:3])[:, :, 0]
    return np.column_stack((col[:, 1], -col[:, 0])), area


def distribution(b, area, limit):
    require(
        len(area) == len(b) > 0
        and (area > 0).all()
        and (b >= 0).all()
        and np.isfinite(area).all()
        and np.isfinite(b).all(),
        "material distribution",
    )
    mask = b > limit
    idx = np.argsort(b)
    target = np.cumsum(area[idx])

    def percentile(f):
        return float(b[idx[np.searchsorted(target, f * target[-1])]])

    total = float(area.sum())
    excess = float(area[mask].sum())
    return dict(
        cells=len(area),
        area_m2=total,
        limit_t=limit,
        max_t=float(b.max()),
        q99_t=percentile(0.99),
        q999_t=percentile(0.999),
        over_cells=int(mask.sum()),
        over_area_m2=excess,
        over_fraction=excess / total,
    )


def analyze(nodes, cells, geo):
    b, area = element_field(nodes, cells)
    norm = np.linalg.norm(b, axis=1)
    statistics = {}
    for key, group in [("rotor", 20), ("stator", 10)]:
        (label,) = [i for i, m in enumerate(geo["labels"]) if m["group"] == group]
        prop = geo["materials"][geo["labels"][label]["material"]]
        selected = cells[:, 3] == label
        stats = distribution(norm[selected], area[selected], prop["bh_t_am"][-1][0])
        peak = np.flatnonzero(selected)[np.argmax(norm[selected])]
        stats.update(
            material=prop["name"],
            label=label,
            group=group,
            peak_element=int(peak),
            peak_xy_m=nodes[cells[peak, :3], :2].mean(axis=0).tolist(),
        )
        statistics[key] = stats
    return statistics


def direct_area(solver, fem, solution):
    pinned(solver, ENGINE["solver_sha256"])
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "trial.fem").write_bytes(fem)
        (p / "trial.ans").write_bytes(solution)
        (p / "area.lua").write_bytes(LUA)
        proc = subprocess.run(
            [str(solver.resolve()), "--quiet", "--lua-script", "area.lua"],
            cwd=p,
            check=True,
            timeout=90,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        require((p / "trial.ans").read_bytes() == solution, "postprocessor changed solution")
    return proc.stdout


def check_area(raw, stats):
    text = raw.decode("ascii")
    require(
        not any(
            k in text.lower() for k in ("error", "failed", "nonconver", "abort", "newton iteration")
        ),
        "area log errors",
    )
    (line,) = [x for x in text.splitlines() if x.startswith("IRON ")]
    _, rotor, stator = line.split()
    for key, value in (("rotor", rotor), ("stator", stator)):
        area = float(value)
        require(
            math.isclose(stats[key]["area_m2"], area, rel_tol=1e-10, abs_tol=1e-14),
            "independent " + key + " iron area",
        )
        stats[key]["native_m2"] = area


def coverage(folder, local=None, solver=None, *, check=False):
    pinned(HERE / "MATERIAL.md", SCOPE)
    geo = inventory()["geometry"]
    header = manifest(folder, local)
    require(header["solver_sha256"] == ENGINE["solver_sha256"], "different field binary")
    post = folder / "material"
    if not check:
        require(
            solver is not None and not (folder / "coverage.json").exists(),
            "need pinned solver and fresh output",
        )
        post.mkdir()
    result = {}
    for record in header["rows"]:
        if not anchor(record["index"]):
            continue
        key = record["key"]
        with ZipFile(folder / f"grid{record['grid']}.zip") as z:
            fem = z.read(key + "/trial.fem")
        ans = solution_bytes(folder / "answers" / (key + ".ans.gz"), record)
        nodes, cells = arrays(ans, fem, ENGINE["nodes"][record["grid"]], record["elements"])
        stats = analyze(nodes, cells, geo)
        query = post / (key + ".lua")
        log = post / (key + ".log")
        if not check:
            query.write_bytes(LUA)
            log.write_bytes(direct_area(solver, fem, ans))
        require(query.read_bytes() == LUA, "area query mismatch")
        check_area(log.read_bytes(), stats)
        if check and solver is not None:
            check_area(direct_area(solver, fem, ans), stats)
        result[key] = dict(
            solution=record["answer_sha256"],
            grid=record["grid"],
            angle_deg=record["index"] / 4,
            **stats,
        )
    require(
        result
        and {f.name for f in post.iterdir()}
        == {k + ext for k in result for ext in (".lua", ".log")},
        "material anchor inventory",
    )
    report = dict(
        schema="oeal.hu.material-coverage.v1",
        method=METHOD,
        scope=SCOPE,
        solver_sha256=header["solver_sha256"],
        manifest=sha(folder / "manifest.json"),
        results=result,
    )
    if check:
        match(read(folder / "coverage.json"), report)
    else:
        (folder / "coverage.json").write_bytes(dump(report))
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--input", type=Path)
    p.add_argument("--solver", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    result = coverage(a.folder, read(a.input) if a.input else None, a.solver, check=a.check)
    print("Area beyond last tabulated B-H coordinate in square millimetres")
    for k, r in result["results"].items():
        print(k, *(f"{name} {1e6 * r[name]['over_area_m2']:.8g}" for name in ("rotor", "stator")))
