"""Frozen experiment matrix. Units are SI unless marked explicitly."""

import itertools
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "hu_motion"))
from common import BIAS, CFG, check, read, sha  # noqa: E402

CONTRACT = HERE / "contract.json"
FOLLOWUP = HERE / "followup.json"
SPEC = read(CONTRACT)
PERIOD = CFG["period_s"]
STRIDE = SPEC["speed_stride"]
WINDOW = STRIDE * PERIOD
KT = 1.5 * CFG["pole_pairs"] * CFG["flux_wb"]


def bind_sources(sources):
    for name, expected in read(HERE / "controller-files.json").items():
        check(sha(sources / name) == expected, f"speed dependency differs: {name}")
    sys.path.insert(0, str(sources / "carrier"))


def trials():
    yield from itertools.product(SPEC["fixtures"], ("speed", "pulse"), SPEC["profiles"], (1, 2))
    yield from itertools.product(SPEC["fixtures"], ("pulse",), ("predict",), (1, 2))


def stem(trial):
    name, task, profile, n = trial
    return f"{name}-{task}-{profile}-n{n}"


def motion_case(trial):
    name, task, _, n = trial
    s = SPEC["fixtures"][name]
    mode = "hu_dual" if task == "speed" else BIAS["candidate"]
    target = s["increment_rad_s"] if task == "speed" else s["pulse_a"]
    return name, target, mode, n, s["deadtime_ns"] / 1_000_000_000
