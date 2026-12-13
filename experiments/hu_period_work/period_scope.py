"""Read only pinned P7 scan queries, P9 slotted-motor code, FEM models and the P9 table."""

import gzip
import hashlib
import io
import json
import math
import sys
import tarfile
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = HERE.parent / "hu_speed/angle_work"
HISTORY = OLD / "cogging-audit.tar.xz"
CONTRACT = "0d6c58fa43a94e988b77639c3f0bd4424b8babcbc94dbe329d9ff6893f5a7517"
REGISTRATION = "5c63a56a53a9a08fc6ff8d26a31acef1d94eb672"
INPUT = "oeal.hu.period-input.v1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned(path, expected):
    require(sha(path) == expected, "unexpected source " + str(path))


def dump(data):
    return (
        json.dumps(data, allow_nan=False, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()


def read(path):
    return json.loads(path.read_bytes())


pinned(HERE / "contract.json", CONTRACT)
SPEC = read(HERE / "contract.json")
for name, expected in SPEC["pins"].items():
    pinned(ROOT / name, expected)
PLAN = SPEC["plan"]
ENGINE = SPEC["backend"]
CHECKS = SPEC["checks"]
TABLE_INPUT = HERE.parent / "hu_refinement/refinement.zip"
DRIVE = read(HERE.parent / "hu_wrap_work/evidence/report.json")
BASE = next(r for r in DRIVE["records"] if r["key"] == CHECKS["path_key"])
BUDGET = BASE["work"]["k0_j"] * CHECKS["mechanical_fraction"]
require(math.isclose(BUDGET, 0.0007225, rel_tol=1e-14), "inconsistent drive energy")
SCRIPTS = ("p7_femm_reference", "p7_slotless_model", "p7_live_xfemm", "p7_live_slotted")


def files():
    """Only read this whitelist. Never import from a user-supplied archive."""
    hashes = read(ROOT / "benchmarks/hu_field/p9-files.json")
    result = {}
    with ZipFile(TABLE_INPUT) as outer, ZipFile(io.BytesIO(outer.read("replay.zip"))) as inner:
        for name in SCRIPTS:
            key = "benchmarks/" + name + ".py"
            b = inner.read("p9-source/" + key)
            require(digest(b) == hashes[key], "P9 driver mismatch")
            result[name + ".py"] = b
        table = gzip.decompress(inner.read("plant.json.gz"))
        require(digest(table) == ENGINE["plant_sha256"], "P9 map")
    with tarfile.open(HISTORY) as archive:
        src = archive.extractfile("benchmarks/p7_cogging_scan.py").read()
        require(digest(src) == ENGINE["scan_sha256"], "P7 scan")
        result["p7_cogging_scan.py"] = src
    return result, json.loads(table)


def models():
    with ZipFile(HERE / "models.zip") as archive:
        require(len(archive.namelist()) == 3, "model count")
        result = {}
        for i, h in enumerate(ENGINE["grids"]):
            name = f"grid{i}-open/Femm/SPMSM_001_model.fem"
            data = archive.read(name)
            require(digest(data) == h, "different FEM model")
            result[name] = data
    return result


def prepare(folder):
    scripts = files()[0]
    for name, b in {**scripts, **models()}.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b)
    names = [script[:-3] for script in scripts]
    prior = {k: sys.modules[k] for k in names if k in sys.modules}
    for name in names:
        sys.modules.pop(name, None)
    sys.path.insert(0, str(folder))
    try:
        import p7_cogging_scan as scan

        for name, raw in scripts.items():
            module = sys.modules[name[:-3]]
            pinned(Path(module.__file__), digest(raw))
    finally:
        sys.path.pop(0)
        for name in names:
            sys.modules.pop(name, None)
        sys.modules.update(prior)
    return scan


def plan(local=None):
    """(grid, quarter-degree index) keys make the two 90-degree endpoints distinct."""
    if local is None:
        return [(g, i) for g in range(3) for i in range(PLAN["points_per_grid"])]
    required = {"schema", "grid", "start_deg", "end_deg", "step_deg"}
    require(
        type(local) is dict and set(local) == required and local["schema"] == INPUT,
        "input version or keys",
    )
    g = local["grid"]
    require(type(g) is int and g in range(3), "grid must be 0, 1 or 2")
    for key in ("start_deg", "end_deg", "step_deg"):
        value = local[key]
        require(
            type(value) in (int, float) and 0 <= value <= 90 and float(4 * value).is_integer(),
            "quarter-degree range " + key,
        )
    start, end, step = (int(4 * local[k]) for k in ("start_deg", "end_deg", "step_deg"))
    require(
        start < end and step in (1, 2, 4) and (end - start) % step == 0,
        "incomplete angular interval",
    )
    return [(g, i) for i in range(start, end + 1, step)]


def identity(g, i):
    return f"g{g}-{i:03d}"


def anchor(i):
    return i / 4 in PLAN["anchors_deg"]
