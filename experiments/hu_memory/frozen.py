"""Pin the parent inputs, call its actual schedule and add one separate reserve."""

import hashlib
import importlib
import itertools
import json
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent
ROOT = HOME.parents[1]
RELEASE = HOME.parent / "hu_release"
FROZEN = "0392b2315ff4f3f29bcf94511c47d58ebc0ef92ed734d70b3010a412bf1234d9"


def pin(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("invalid input digest: " + str(path))
    return data


SPEC = json.loads(pin(HOME / "contract.json", FROZEN))
for name, sha in SPEC["sources"].items():
    pin(ROOT / name, sha)

sys.path.insert(0, str(RELEASE))
base = importlib.import_module("basis")
require = base.require
require(Path(base.__file__).resolve() == RELEASE / "basis.py", "wrong basis")
b = base.b
CFG = base.CFG
COST = SPEC["energy"]
PREC = SPEC["precision"]
ORDER = SPEC["policies"]
PARENT = RELEASE / "evidence"
PARENT_RAW = json.loads((PARENT / "manifest.json").read_bytes())["records"]
PARENT_REVIEW = json.loads((PARENT / "review.json").read_bytes())["results"]
REGRESSION = {
    k for k, r in PARENT_REVIEW.items() if r["dual"]["delivery"] and not r["edge"]["delivery"]
}
require(len(REGRESSION) == 14 and len(PARENT_RAW) == len(PARENT_REVIEW) == 244, "parent count")
require(
    ORDER == ["dual", "edge", "off"] and CFG["period_s"] == 50e-6 and CFG["halves_per_tick"] == 2,
    "clock",
)


def grid():
    items = base.grid()
    require(set(items) == set(PARENT_RAW), "parent grid")
    p = SPEC["fresh"]
    fields = (p["hz"], p["scale"], p["target_a"], p["profiles"])
    for j, (hz, s, a, name) in enumerate(itertools.product(*fields)):
        items[f"reserve-{j:03d}"] = b.Task(
            p["group"],
            hz,
            s,
            a,
            p["pulse_ticks"],
            p["recovery_ticks"],
            p["bias"],
            name,
            *p["profiles"][name],
        )
    require(len(items) == len(set(items.values())) == 268, "reserved grid")
    return items
