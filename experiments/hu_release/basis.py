"""Identical inputs for four frozen policies. Shared values come from #138."""

import hashlib
import importlib
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = HERE.parent / "hu_finite"
HASH = "d1911d52b0a933b11cd6ec9fed9fd3fa979119ed4c9817f27fbdd48296cdfd98"


def verify_source(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("source mismatch: " + str(path))
    return data


STUDY = json.loads(verify_source(HERE / "contract.json", HASH))
for rel, digest in STUDY["sources"].items():
    verify_source(ROOT / rel, digest)
sys.path.insert(0, str(PARENT))
b = importlib.import_module("binding")
prior = importlib.import_module("audit")
b.require(Path(prior.__file__).resolve() == PARENT / "audit.py", "wrong parent auditor")

b.require(Path(b.__file__).resolve() == PARENT / "binding.py", "wrong parent")
EDGE = json.loads((b.RECOVERY / "edge-contract.json").read_bytes())
b.require(
    EDGE["return_contract_sha256"]
    == b.PLAN["source_sha256"]["benchmarks/hu_recovery/return-contract.json"],
    "unbound release thresholds",
)
POLICIES = STUDY["policies"]
NUM = STUDY["numeric"]
CFG = dict(b.BASE, max_horizon_ticks=b.SPANS["max_horizon_ticks"])
REGISTRY = json.loads((PARENT / "evidence/manifest.json").read_bytes())["records"]
BASE_REVIEW = json.loads((PARENT / "evidence/review.json").read_bytes())["results"]
require = b.require


def grid():
    contract = STUDY["fresh"]
    out = {k: v for k, v in b.grid().items() if v.group != "long"}
    require(len(out) == 220, "missing parent design")
    items = itertools.product(contract["scale"], contract["target_a"], contract["profiles"])
    for i, (scale, amplitude, profile) in enumerate(items):
        out[f"fresh-{i:03d}"] = b.Task(
            "fresh",
            contract["hz"],
            scale,
            amplitude,
            contract["pulse_ticks"],
            contract["recovery_ticks"],
            contract["bias"],
            profile,
            *contract["profiles"][profile],
        )
    require(len(out) == len(set(out.values())) == 244, "input design")
    return out


def compatible(t):
    return t.profile == "now" and (t.scale == 1 or t.bias == "calibrated") and t.group != "local"


def short_task(hz, scale, target_a, pulse_ticks, age_ns, profile):
    # Same bounds as the previous portable query.
    from local import cases

    opts = cases(hz, scale, target_a, age_ns, pulse_ticks)
    require(profile in opts, "unknown profile")
    require(profile != "now" or age_ns == 0, "fresh sample must use zero age")
    return opts[profile]
