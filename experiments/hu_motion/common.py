"""Pinned inputs and clocks for the moving SPMSM_001 transfer experiment."""

import itertools
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "benchmarks/hu_field"), str(ROOT / "benchmarks/hu_recovery")]
from fixture import CONTRACT, check, read, sha, write  # noqa: E402, F401
from simulate import CONTEXT  # noqa: E402

REGISTER = HERE / "contract.json"
CFG = {**read(CONTRACT), **read(CONTEXT), **read(REGISTER)}


BIAS_CONTRACT = HERE / "bias-contract.json"
BIAS = read(BIAS_CONTRACT)
HOLDOUT = BIAS["holdout"]
SCENARIOS = {**CFG["scenarios"], HOLDOUT["name"]: HOLDOUT}


def primary_cases():
    for scenario, target, mode, n in itertools.product(
        CFG["scenarios"], CFG["targets_a"], CFG["modes"], CFG["refinements"]
    ):
        yield scenario, target, mode, n, CFG["deadtime_s"]
        if n == 2 and mode != "hu_tracking":
            yield scenario, target, mode, n, 0.0


def cases():
    yield from primary_cases()
    for scenario, target, n in itertools.product(SCENARIOS, CFG["targets_a"], CFG["refinements"]):
        modes = [BIAS["candidate"]]
        dead = CFG["deadtime_s"]
        if scenario == HOLDOUT["name"]:
            modes += ["hu_dual", "hu_return_edge"]
            dead = HOLDOUT["deadtime_s"]
        for mode in modes:
            yield scenario, target, mode, n, dead


def filename(case):
    scenario, target, mode, n, dead = case
    return f"{scenario}_{target:+.2f}A_{mode}_n{n}_{round(dead * 1e9)}ns.npz"


def same_report(observed, expected, path="report"):
    if isinstance(expected, dict):
        check(observed.keys() == expected.keys(), path)
        for key, value in expected.items():
            same_report(observed[key], value, path + "." + key)
    elif isinstance(expected, list):
        for n, (a, b) in enumerate(zip(observed, expected, strict=True)):
            same_report(a, b, f"{path}[{n}]")
    elif type(expected) is float:
        check(math.isclose(observed, expected, abs_tol=1e-11, rel_tol=1e-8), path)
    else:
        check(observed == expected, path)
