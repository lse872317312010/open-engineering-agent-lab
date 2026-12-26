"""Scope and identity of the six interventions derived from #144."""

import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "hu_wrap_work"
STEPS = HERE.parent / "hu_loaded_steps"
REGISTER = "07d74eb93882687f14cf64274645acdb3372a905"
KIT = "535cb343cf8c17d1d6cbfe03ad4a8e85be99d5f9e52b0c2631bfae014ac99ff7"
INDEX = "92659d88008c5a45e52fea2cb962ddd8a7a634a07f27783dda91a1a5c33f243e"
CHANNELS = {"ia": ("a",), "ib": ("b",), "both": ("a", "b")}
DIRECTIONS = {4: ("A", "D", "C", "X"), 8: ("D", "A", "B", "Y")}
CASES = tuple((n, group) for group in CHANNELS for n in DIRECTIONS)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked(path, digest):
    check(not path.is_symlink() and sha(path) == digest, f"unrecognized {path.name}")
    return path


def cold_sources(folder):
    """Only use the pinned offline distribution. No ambient OEAL install is required."""
    bundle = checked(PARENT / "hu-wrap-work.zip", KIT)
    top = folder / "kit"
    with ZipFile(bundle) as z:
        z.extractall(top)
    sys.path[:0] = [str(top / "experiments/hu_wrap_work"), str(top / "src")]
    import scope
    from design import extract
    from protocol import bind_sources

    check(scope.HERE == top / "experiments/hu_wrap_work", "loaded a different #144")
    target = folder / "sources"
    extract(target)
    bind_sources(target)
    return target, scope.pairing(scope.ONTIME, "pred_off", 4)


def inputs(pair):
    manifest = checked(PARENT / "evidence/manifest.json", INDEX)
    rows = json.loads(manifest.read_bytes())["files"]
    paths = {}
    for role in "ADBCXY":
        trial = pair[role]
        row = rows[trial.key]
        root = STEPS if role in "AD" else PARENT
        name = row["trace"]
        check(name == trial.key + ".npz", "input filename")
        paths[role] = checked(root / "evidence" / name, row["sha256"])
    return paths


def stem(n, group):
    check((n, group) in CASES, "unregistered intervention")
    return f"n{n}-{group}"


def header():
    return dict(
        schema="oeal.hu.aperture-channels.v1",
        level="model_simulated",
        register=REGISTER,
        kit_sha256=KIT,
        parent_index_sha256=INDEX,
        producer={p: sha(HERE / p) for p in ("study.py", "produce.py", "PROTOCOL.md")},
    )


def write(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(value, out, indent=2, allow_nan=False)
        out.write("\n")
