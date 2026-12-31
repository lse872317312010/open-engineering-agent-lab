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


RETURN = HERE / "return-contract.json"
EDGE = HERE / "edge-contract.json"
PROTOCOLS = {"baseline": CONTRACT, "tracking": TRACKING, "return": RETURN, "edge": EDGE}


def groups(cfg, stage):
    if stage == "baseline":
        return [("registered", cfg)]
    tracking = read(TRACKING)
    check(tracking["parent_contract_sha256"] == sha(CONTRACT), "tracking parent contract changed")
    early = {**cfg, **tracking["holdout"], "pole_stress_scales": []}
    if stage == "tracking":
        return [("matched", {**cfg, "controllers": [tracking["candidate"]]}), ("holdout700", early)]
    bounded = read(RETURN)
    check(
        stage in ("return", "edge") and bounded["tracking_contract_sha256"] == sha(TRACKING),
        "return parent contract changed",
    )
    patch = {
        "controllers": [bounded["candidate"]],
        "max_horizon_ticks": bounded["max_horizon_ticks"],
    }
    cases = [
        ("bounded", {**cfg, **patch}),
        ("replay700", {**early, **patch}),
        ("holdout900", {**cfg, **patch, **bounded["new_holdout"], "pole_stress_scales": []}),
    ]
    if stage == "return":
        return cases
    edge = read(EDGE)
    check(edge["return_contract_sha256"] == sha(RETURN), "edge parent contract changed")
    replay = [(scope, {**params, "controllers": [edge["candidate"]]}) for scope, params in cases]
    replay.append(
        ("holdout1050", {**cfg, **patch, **edge["new_holdout"], "pole_stress_scales": []})
    )
    return replay
