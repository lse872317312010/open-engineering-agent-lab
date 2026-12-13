"""Resolve the frozen scope before importing any experiment module."""

import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = HERE.parent / "hu_loaded_steps"
KIT = PARENT / "hu-loaded-steps.zip"
REGISTER = "af13bf0713366e0728f1b4ba507e5a27d2a0195f"
CONTRACT = "129c916ead3f0b4f81f34591cf729625ff66367224378b9aa3b7f476107afa59"


def pinned(path, h):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != h:
        raise ValueError("unexpected source " + str(path))
    return data


SPEC = json.loads(pinned(HERE / "contract.json", CONTRACT))
for filename, sha256 in SPEC["pins"].items():
    pinned(PARENT / filename, sha256)
with ZipFile(KIT) as z:
    for key in z.namelist():
        if key.endswith(".py"):
            pinned(ROOT / key, hashlib.sha256(z.read(key)).hexdigest())

sys.path.insert(0, str(PARENT))
from plan import PROFILES, RAW, Cell, Trial, all_trials, check, points, read, request  # noqa: E402

LAST = read(PARENT / "evidence/report.json")
ORIGINAL = {r["key"]: r for r in LAST["records"] if r["role"] == "natural"}
TARGET = SPEC["target"]
SINGLE = SPEC["one_sample"]
LEVELS = SPEC["levels"]
ONTIME = next(p for p in points() if p.key == TARGET)
check(SPEC["profiles"] == PROFILES and len(ORIGINAL) == 120, "parent matrix")


def base(t):
    return t.donor is None and t.key in ORIGINAL


def original_path(name):
    row = ORIGINAL[name]
    return (RAW if row["origin"] == "#142" else PARENT / "evidence") / row["trace"]


def pairing(p, arm, n):
    check(arm in PROFILES and n in LEVELS[:-1], "unknown adjacent pair")
    a = Cell(p, arm, n)
    d = Cell(p, arm, 2 * n)
    pair = dict(A=Trial(a), D=Trial(d), R=Trial(d, a, "R"), B=Trial(d, a, "B"), C=Trial(a, d, "C"))
    if p.key == TARGET and arm == SINGLE["arm"] and n == SINGLE["n"]:
        pair.update(X=Trial(a, d, "X"), Y=Trial(d, a, "Y"))
    return pair


def targets(local=None):
    return ONTIME if local is None else request(local)


def schedule(local=None):
    q = targets(local)
    seq = [] if local is not None else [t for t in all_trials() if t.donor is None]
    for arm in PROFILES:
        for n in LEVELS:
            t = Trial(Cell(q, arm, n))
            if not base(t):
                seq.append(t)
    for arm in PROFILES:
        for n in LEVELS[:-1]:
            seq.extend(t for t in pairing(q, arm, n).values() if t.donor)
    check(len(seq) == len(set(t.key for t in seq)) == (144 if local is None else 26), "scope size")
    return seq
