"""Resolve the existing study and its frozen sampling and motion contracts."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent / "hu_speed"), str(HERE.parent / "hu_speed" / "angle_work")]
from protocol import CFG, CONTRACT, SPEC, STRIDE, WINDOW, bind_sources  # noqa: E402,F401

# isort: split
from common import check, read, sha, write  # noqa: E402,F401

CONDITIONS = HERE / "contract.json"
PLAN = read(CONDITIONS)
FIX = PLAN["fixtures"]
check(CFG["reference_limit_a"] == 0.88 and CFG["phase_peak_review_a"] == 0.95, "parent limits")
check(STRIDE == 20 and WINDOW == 0.001 and SPEC["J_kg_m2"] == 0.002, "parent clock or inertia")


def trials():
    for name in FIX:
        for policy in PLAN["policies"]:
            for n in (1, 2):
                yield name, policy, n


def stem(trial):
    name, policy, n = trial
    return f"{name}-{policy}-n{n}"


def case(trial):
    name, _, n = trial
    s = FIX[name]
    return name, s["increment_rad_s"], "hu_dual", n, s["deadtime_ns"] / 1_000_000_000
