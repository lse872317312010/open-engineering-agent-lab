"""Parse the saved Lua, FEM, ANS and solver text without calling the scan producer."""

import gzip
import math
import re
import subprocess
import tarfile
import tempfile
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from period_scope import (
    CONTRACT,
    ENGINE,
    HERE,
    HISTORY,
    REGISTRATION,
    anchor,
    digest,
    dump,
    identity,
    models,
    pinned,
    plan,
    read,
    require,
    sha,
)

RAW = ("query.lua", "trial.fem", "last-solver.log")
HEX = re.compile(r"[0-9a-f]{64}")


@lru_cache(maxsize=1)
def template():
    with tarfile.open(HISTORY) as saved:
        name = "evidence/no-load/original/0.000000000/query.lua"
        data = saved.extractfile(name).read()
    require(data.count(b'mi_modifyboundprop("bc_ag2",10,22.5)') == 1, "angle template")
    return data


def query(i):
    return template().replace(
        b'mi_modifyboundprop("bc_ag2",10,22.5)',
        f'mi_modifyboundprop("bc_ag2",10,{ENGINE["origin_deg"] + i / 4:.17g})'.encode("ascii"),
    )


def tokens(blob):
    """Numeric comparison of the FEM serialization, including geometry and B-H points."""

    def val(s):
        try:
            x = float(s)
        except ValueError:
            return s
        require(math.isfinite(x), "nonfinite FEM value")
        return x

    return [
        tuple(val(word) for word in line.split())
        for line in blob.decode("ascii").splitlines()
        if line.strip()
    ]


@lru_cache(maxsize=3)
def fixture(g):
    original = models()[f"grid{g}-open/Femm/SPMSM_001_model.fem"]
    rows = tokens(original)
    # This xFEMM save path omits DoSmartMesh=0 and writes PrevSoln first.
    require(
        rows[4] == ("[DoSmartMesh]", "=", 0)
        and rows[10][0] == "[PrevType]"
        and rows[11][0] == "[PrevSoln]",
        "unexpected FEM header",
    )
    rows[10], rows[11] = rows[11], rows[10]
    del rows[4]
    start = rows.index(("<BdryName>", "=", '"bc_ag2"'))
    pos = rows.index(("<innerangle>", "=", ENGINE["origin_deg"]), start)
    require(rows[pos + 1] == ("<outerangle>", "=", 0), "outer reference")
    return tuple(rows), pos


def check_fem(data, g, i):
    ref, pos = fixture(g)
    rows = tokens(data)
    require(
        len(rows) == len(ref) and rows[pos] == ("<innerangle>", "=", ENGINE["origin_deg"] + i / 4),
        "rotor angle",
    )
    rows[pos] = ref[pos]
    require(tuple(rows) == ref, "FEM geometry, material or excitation")


def parse_log(data, grid, *, post=False):
    lines = data.decode("ascii").splitlines()
    values = [s.split()[1:] for s in lines if s.startswith("NOLOAD ")]
    require(len(values) == 1 and len(values[0]) == 9, "one native field result")
    if not post:
        iterations = [
            int(k) for s in lines for k in re.findall(r"^Newton Iteration\(([0-9]+)\)", s)
        ]
        require(
            iterations
            and iterations == list(range(len(iterations)))
            and lines.count("FEASolver::LoadProblemFile") == 1,
            "nonlinear iteration log",
        )
    require(
        not any(re.search(r"(?i)error|failed|nonconver|abort", s) for s in lines), "solver error"
    )
    v = list(map(float, values[0]))
    require(all(math.isfinite(x) for x in v), "nonfinite native result")
    a, b, c, stress, gap, domain, band, depth, nodes = v
    require(
        a == b == c == 0
        and nodes == ENGINE["nodes"][grid]
        and depth == 1
        and domain > 0
        and band > 0,
        "wrong excitation, mesh, depth or energy",
    )
    scale = ENGINE["stack_m"] / depth
    return dict(
        stress_nm=stress * scale,
        gap_nm=gap * scale,
        domain_j=domain * scale,
        band_j=band * scale,
        nodes=int(nodes),
        newton_iterations=None if post else len(iterations),
    )


def read_point(record, g, i, bodies, keep):
    name = identity(g, i)
    saved = anchor(i) or keep
    keys = {"key", "grid", "index", "elements", "files", "answer_sha256", "observation"}
    require(set(record) == (keys | {"answer_gz"} if saved else keys), "record fields")
    require(
        record["key"] == name
        and type(record["grid"]) is int
        and record["grid"] == g
        and type(record["index"]) is int
        and record["index"] == i,
        "grid or angle index",
    )
    require(
        bool(HEX.fullmatch(record["answer_sha256"]))
        and (not saved or bool(HEX.fullmatch(record["answer_gz"]))),
        "answer hash",
    )
    require(
        set(bodies) == set(RAW) and record["files"] == {k: digest(v) for k, v in bodies.items()},
        "raw digest",
    )
    require(bodies["query.lua"] == query(i), "wrong P7 query or mechanical position")
    check_fem(bodies["trial.fem"], g, i)
    x = parse_log(bodies["last-solver.log"], g)
    m = record["elements"]
    require(type(m) is int and x["nodes"] < m < 2 * x["nodes"], "element count")
    obs = record["observation"]
    expected = dict(
        mode=("drive", "original", "refined")[g],
        angle_deg=i / 4,
        template_sha=ENGINE["grids"][g],
        nodes=x["nodes"],
        log_sha=record["files"]["last-solver.log"],
        query_sha=record["files"]["query.lua"],
        domain_j=x["domain_j"],
        band_j=x["band_j"],
        gap_mnm=x["gap_nm"] * 1000,
        stress_mnm=x["stress_nm"] * 1000,
    )
    require(obs.keys() == expected.keys(), "record schema")
    for k, v in expected.items():
        if type(v) is float:
            require(
                type(obs[k]) in (float, int)
                and math.isclose(obs[k], v, rel_tol=2e-15, abs_tol=1e-15),
                "reconstructed " + k,
            )
        else:
            require(obs[k] == v, "source " + k)
    return dict(
        **x,
        key=name,
        grid=g,
        angle_deg=i / 4,
        elements=m,
        solution=record["answer_sha256"],
        retained=saved,
    )


def arrays(solution, fem, n, m):
    start = fem + b"[Solution]\n"
    require(solution.startswith(start), "ANS belongs to another FEM")
    lines = solution[len(start) :].splitlines()
    require(
        len(lines) > n + m + 2
        and int(lines[0]) == n
        and int(lines[n + 1]) == m
        and int(lines[n + m + 2]) == 36,
        "ANS mesh counts",
    )
    # Values are saved by xFEMM as x, y, A_z, boundary code and triangles
    # (node_1, node_2, node_3, block). Retain SI coordinates.
    nodes = np.fromstring(b"\n".join(lines[1 : n + 1]), sep=" ").reshape(n, 4)
    cells = np.fromstring(b"\n".join(lines[n + 2 : n + m + 2]), sep=" ", dtype=np.int64).reshape(
        m, 4
    )
    require(
        np.isfinite(nodes).all() and np.max(abs(nodes[:, :2])) < 0.1, "finite planar coordinates"
    )
    tri = cells[:, :3]
    require(
        tri.min() >= 0 and tri.max() < n and cells[:, 3].min() >= 0 and cells[:, 3].max() < 36,
        "mesh index range",
    )
    return nodes[:, :3], cells


def solution_bytes(path, record):
    pinned(path, record["answer_gz"])
    with gzip.open(path, "rb") as f:
        body = f.read(16 * 1024 * 1024 + 1)
    require(
        len(body) <= 16 * 1024 * 1024 and digest(body) == record["answer_sha256"],
        "saved ANS mismatch",
    )
    return body


def reprocess(solver, i, fem, answer, expected, *, comparison_sha=None):
    """Only use the pinned query tail after loading an existing field solution."""
    require(
        sha(solver) == (comparison_sha or ENGINE["solver_sha256"]), "unregistered postprocessor"
    )
    suffix = query(i).split(b"mi_loadsolution()", 1)[1]
    task = b'open("trial.fem")\nmi_loadsolution()' + suffix
    require(b"mi_analyze" not in task, "unexpected new solution")
    with tempfile.TemporaryDirectory() as tmp:
        here = Path(tmp)
        (here / "trial.fem").write_bytes(fem)
        (here / "trial.ans").write_bytes(answer)
        (here / "post.lua").write_bytes(task)
        proc = subprocess.run(
            [str(solver.resolve()), "--quiet", "--lua-script", "post.lua"],
            cwd=tmp,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=90,
        )
        reread = parse_log(proc.stdout, expected["grid"], post=True)
        for k in ("nodes", "stress_nm", "gap_nm", "domain_j", "band_j"):
            require(
                math.isclose(reread[k], expected[k], abs_tol=1e-12, rel_tol=1e-12),
                "ANS postprocessing " + k,
            )
        require((here / "trial.ans").read_bytes() == answer, "mutated ANS")
        return task, proc.stdout


def manifest(folder, local=None):
    header = read(folder / "manifest.json")
    tasks = plan(local)
    require(
        set(header)
        == {
            "rows",
            "zips",
            "local",
            "source",
            "schema",
            "registration",
            "contract",
            "solver_sha256",
            "keep_all",
        },
        "manifest schema",
    )
    require(
        header["schema"] == "oeal.hu.period-raw.v1"
        and header["registration"] == REGISTRATION
        and header["contract"] == CONTRACT,
        "registration",
    )
    require(
        header["source"] == {k: sha(HERE / k) for k in ("scan_period.py", "period_scope.py")},
        "producer files",
    )
    require(
        type(header["keep_all"]) is bool and bool(HEX.fullmatch(header["solver_sha256"])),
        "solver identifier",
    )
    require(dump(header["local"]) == dump(local), "actual request")
    expected = [identity(g, i) for g, i in tasks]
    require(
        [r["key"] for r in header["rows"]] == expected,
        "expected every registered angle once in order",
    )
    require(
        set(header["zips"]) == {f"grid{g}.zip" for g, i in tasks}
        and {p.name for p in folder.glob("grid*.zip")} == set(header["zips"]),
        "mesh inventory",
    )
    answers = {identity(g, i) + ".ans.gz" for g, i in tasks if anchor(i) or header["keep_all"]}
    require({p.name for p in (folder / "answers").glob("*")} == answers, "answer inventory")
    for name, h in header["zips"].items():
        pinned(folder / name, h)
    return header


def parse_all(folder, local=None, solver=None, post_folder=None):
    h = manifest(folder, local)
    if solver is not None:
        pinned(solver, ENGINE["solver_sha256"])
    tasks = plan(local)
    result = []
    groups = sorted({g for g, i in tasks})
    registry = dict(zip(tasks, h["rows"], strict=True))
    if post_folder is not None:
        require(solver is not None, "postprocessing requires solver")
        post_folder.mkdir(parents=True)
    for g in groups:
        seq = [i for mesh, i in tasks if mesh == g]
        with ZipFile(folder / f"grid{g}.zip") as packed:
            keys = [f"{identity(g, i)}/{k}" for i in seq for k in RAW]
            require(
                packed.namelist() == keys and all(f.file_size <= 65536 for f in packed.infolist()),
                "unexpected archive entry",
            )
            for i in seq:
                record = registry[g, i]
                body = {k: packed.read(identity(g, i) + "/" + k) for k in RAW}
                x = read_point(record, g, i, body, h["keep_all"])
                if x["retained"]:
                    path = folder / "answers" / (x["key"] + ".ans.gz")
                    answer = solution_bytes(path, record)
                    arrays(answer, body["trial.fem"], x["nodes"], x["elements"])
                    if solver is not None:
                        query_bytes, log = reprocess(solver, i, body["trial.fem"], answer, x)
                        if post_folder is not None:
                            (post_folder / (x["key"] + ".lua")).write_bytes(query_bytes)
                            (post_folder / (x["key"] + ".log")).write_bytes(log)
                result.append(x)
    for g in groups:
        counts = {r["elements"] for r in result if r["grid"] == g}
        require(len(counts) == 1, "triangle count changed with angle")
    return result, h["solver_sha256"]


def audit_post(folder, rows):
    wanted = {r["key"] + suffix for r in rows if r["retained"] for suffix in (".lua", ".log")}
    require({f.name for f in folder.iterdir()} == wanted, "missing postprocessor input or output")
    for x in rows:
        if not x["retained"]:
            continue
        t = query(round(x["angle_deg"] * 4))
        expected = b'open("trial.fem")\nmi_loadsolution()' + t.split(b"mi_loadsolution()", 1)[1]
        require((folder / (x["key"] + ".lua")).read_bytes() == expected, "postprocessor script")
        z = parse_log((folder / (x["key"] + ".log")).read_bytes(), x["grid"], post=True)
        require(
            all(
                math.isclose(z[k], x[k], rel_tol=1e-12, abs_tol=1e-12)
                for k in ("stress_nm", "gap_nm", "domain_j", "band_j", "nodes")
            ),
            "different stored postprocessor output",
        )
