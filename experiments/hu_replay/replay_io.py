"""Counterfactual drive inputs at the aperture and blanked-leg boundaries only."""

import ctypes as ct
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
from isolates import UNIT, discrepancy, rails_expected, require, sha

# Local to a worker process. No solver object or command history passes between jobs.
_donor = None
_masks = None
_history = None
_override = None


def observation(col):
    if _donor is None:
        return None
    return _donor[
        {"a": "probe_ia", "b": "probe_ib", "bus": "probe_bus", "encoder": "nominal_theta"}[col]
    ]


def capture(feedback, k, state, bus, applied):
    if _donor is not None:
        a, b = _donor["probe_ia"][k + 1], _donor["probe_ib"][k + 1]
        abc = np.array([a, b, -a - b])
        state = replace(
            state,
            theta_rad=_donor["nominal_theta"][k + 1],
            field=replace(state.field, current_abc_a=abc),
        )
        bus = _donor["probe_bus"][k + 1]
    feedback.capture_half(k, state, bus, applied)


def install(lib, donor, lock):
    global _donor, _masks, _history, _override
    _donor, _masks, _history, _override = donor, None, None, None
    fn = ct.CDLL(str(lib)).replay_mask
    fn.argtypes = [ct.c_void_p, ct.c_longlong]
    fn.restype = ct.c_longlong
    if lock:
        require(donor is not None, "missing rail donor")
        _masks = np.ascontiguousarray(donor["rails"].repeat(2), dtype="u1")
        require(_masks.ndim == 1 and _masks.max() <= 7, "invalid rail input")
        require(fn(_masks.ctypes.data, _masks.size) == 0, "retained rail buffer")
    else:
        require(fn(None, 0) == 0, "stale native input")
    return fn


def clear(fn, complete):
    global _donor, _masks, _history
    used = fn(None, 0)
    expected = 0 if _masks is None else int(_masks.size)
    _donor, _masks, _history = None, None, None
    if complete:
        require(used == expected, "rail consumption")


def rail_check(z, natural):
    global _override, _history
    require(_history is None, "duplicate rail audit")
    _history = natural.astype("u1") if _masks is not None else True
    if _masks is None:
        return natural
    forced = rails_expected(_donor["rails"], natural, z["edge_blank"])
    end = np.rint(z["edge_end_s"] / UNIT).astype("<i8")
    _override = discrepancy(natural, forced, end)
    return forced


def physical_angle(c, z):
    # Only the first half-carrier endpoint feeds the nominal (unjittered) encoder.
    indices = np.flatnonzero(np.diff(z["edge_half"]) == 1)[::2][:-1]
    require(len(indices) == 40859, "encoder aperture count")
    return np.r_[math.radians(c.setup["angle_deg"]), z["edge_theta_rad"][indices]]


def save_aux(c, z, out):
    require(_history is not None, "skipped gates")
    path = out / (c.key + ".aux.npz")
    np.savez_compressed(
        path,
        encoder=z["encoder"],
        nominal_theta=physical_angle(c, z),
        rails=z["edge_rails"].astype("u1"),
        **({"natural_rails": _history} if _masks is not None else {}),
    )
    require((_override is not None) == bool(getattr(c, "lock", False)), "wrong rail mode")


def metadata(path):
    path = Path(path)
    return dict(
        file=path.name,
        sha256=sha(path.read_bytes()),
        size=path.stat().st_size,
        overridden=_override,
    )
