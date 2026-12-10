"""Frozen inputs and file conventions shared by the experiment and its verifier."""

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE / "contract.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(hz, scale, controller, pulse=None):
    name = f"{hz:.3f}Hz-L{scale:.2f}-{controller}"
    return name if pulse is None else f"{name}-{pulse:+.2f}A"


def check(ok, message):
    if not ok:
        raise ValueError(message)


TRACKING = HERE / "tracking-contract.json"


def groups(cfg, extension=False):
    if not extension:
        return [("registered", cfg)]
    add = read(TRACKING)
    check(add["parent_contract_sha256"] == sha(CONTRACT), "tracking parent contract changed")
    return [
        ("matched", {**cfg, "controllers": [add["candidate"]]}),
        ("holdout", {**cfg, **add["holdout"], "pole_stress_scales": []}),
    ]
