"""Pinned inputs and clocks for the moving SPMSM_001 transfer experiment."""

import itertools
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "benchmarks/hu_field"), str(ROOT / "benchmarks/hu_recovery")]
from fixture import CONTRACT, check, read, sha, write  # noqa: E402, F401
from simulate import CONTEXT  # noqa: E402

REGISTER = HERE / "contract.json"
CFG = {**read(CONTRACT), **read(CONTEXT), **read(REGISTER)}


def cases():
    for scenario, target, mode, n in itertools.product(
        CFG["scenarios"], CFG["targets_a"], CFG["modes"], CFG["refinements"]
    ):
        yield scenario, target, mode, n, CFG["deadtime_s"]
        if n == 2 and mode != "hu_tracking":
            yield scenario, target, mode, n, 0.0


def filename(case):
    scenario, target, mode, n, dead = case
    return f"{scenario}_{target:+.2f}A_{mode}_n{n}_{round(dead * 1e9)}ns.npz"
