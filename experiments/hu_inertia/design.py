"""Registered load geometry, axial packet transformations and acceptance math."""

import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "hu_limits"))
from limits_config import (  # noqa: E402,F401
    CFG,
    FIX,
    PLAN,
    SPEC,
    STRIDE,
    WINDOW,
    bind_sources,
    check,
    read,
    sha,
    write,
)

CONTRACT = HERE / "contract.json"
DESIGN = read(CONTRACT)
BASE = FIX["reverse"]
STACK = DESIGN["stack"]
GATE = SPEC["speed_score"]
PERIOD = CFG["period_s"]
FIRST = SPEC["speed_ticks"]
LONG = round(DESIGN["duration_ms"] * 1e-3 / PERIOD)
TAIL = GATE["tail_ticks"]
START = FIRST - TAIL
check(FIRST == 820 and LONG == 4020 and TAIL == 200 and CFG["pole_pairs"] == 4, "timing")


def inertia(mass):
    check(math.isfinite(mass) and mass >= 0, "invalid added mass")
    return SPEC["J_kg_m2"] + 0.5 * mass * DESIGN["disk"]["radius_m"] ** 2


def offsets(n):
    check(n in STACK["packets"], "unregistered rotor")
    return (np.arange(n) - (n - 1) / 2) * STACK["pitch_deg"] / n


def aggregate(response, theta, dq, shifts):
    """Independent evaluation in each rotor's local dq frame, returned in central dq."""
    flux, torque = 0j, 0.0
    for deg in shifts:
        delta = math.radians(deg)
        rot = np.exp(1j * CFG["pole_pairs"] * delta)
        psi, tau = response(theta + delta, dq * rot.conjugate())
        flux = flux + psi * rot
        torque = torque + tau
    return flux / len(shifts), torque / len(shifts)


def score_windows(error):
    check(len(error) >= TAIL and np.all(np.isfinite(error)), "missing speed endpoints")
    square = np.convolve(error**2, np.ones(TAIL) / TAIL, mode="valid")
    i = int(np.argmax(square))
    return float(np.max(abs(error))), math.sqrt(square[i]), i


def fixture(key):
    return DESIGN["holdout"] if key == "holdout" else BASE


def steps(key):
    return LONG if key in ("nominal", "holdout") else FIRST


def policy_case(trial):
    key, _, _, _, n = trial
    setup = fixture(key)
    return (key, setup["increment_rad_s"], "hu_dual", n, setup["deadtime_ns"] / 1e9)


def stem(t):
    key, _, _, policy, n = t
    return f"{key}-{policy}-n{n}"


def primary(screen):
    for design in [{"key": "parent", "packets": 1, "mass_kg": 0.0}, *screen["shortlist"]]:
        for policy in ("pi", "feedforward"):
            for n in (1, 2):
                yield design["key"], design["packets"], design["mass_kg"], policy, n


def extension(chosen):
    if chosen:
        for key in ("nominal", "holdout"):
            for n in (1, 2):
                yield key, chosen["packets"], chosen["mass_kg"], chosen["policy"], n
