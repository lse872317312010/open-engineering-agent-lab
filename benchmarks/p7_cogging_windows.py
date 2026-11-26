"""Measure time-average torque and ripple over complete tooth periods of a forward trajectory."""

import argparse
import json
import math
from itertools import pairwise
from pathlib import Path

import numpy as np
from p7_local_field_table import sha


def windows(angle, time, torque, target, period):
    """Cut the piecewise-linear dwell trace at exact mechanical-angle crossings."""
    angle, time, torque = (np.asarray(a, dtype=float) for a in (angle, time, torque))
    if not (
        len(angle) == len(time) == len(torque)
        and len(time) > 1
        and period > 0
        and np.isfinite([angle, time, torque]).all()
        and np.isfinite([period, target]).all()
        and np.all(np.diff(angle) >= 0)
        and np.all(np.diff(time) >= 0)
    ):
        raise ValueError("need finite forward angular motion and ordered dwell times")
    edges = np.arange(math.ceil(angle[0] / period), math.floor(angle[-1] / period) + 1) * period
    records = []
    for start, end in pairwise(edges):
        inside = (angle > start) & (angle < end)
        t = np.r_[np.interp(start, angle, time), time[inside], np.interp(end, angle, time)]
        values = np.r_[
            np.interp(start, angle, torque), torque[inside], np.interp(end, angle, torque)
        ]
        span = t[-1] - t[0]
        if span <= 0:
            raise ValueError("angular window has zero duration")
        error = values - target
        square = (error[:-1] ** 2 + error[:-1] * error[1:] + error[1:] ** 2) / 3
        records.append(
            dict(
                start_deg=float(start),
                end_deg=float(end),
                start_ms=float(t[0] * 1000),
                end_ms=float(t[-1] * 1000),
                mean_mnm=float(np.trapezoid(values, t) / span),
                instant_error_rms_mnm=float(np.sqrt(np.dot(np.diff(t), square) / span)),
                peak_to_peak_mnm=float(np.ptp(values)),
            )
        )
    return records


def review(path):
    result = json.loads(path.read_text())
    dwell = result["signals"]["dwell"]
    selected = [r for r in result["rows"] if r["target_mnm"] is not None]
    if not selected or len({r["target_mnm"] for r in selected}) != 1:
        raise ValueError("expected a constant torque request")
    ticks = np.asarray(dwell["tick"])
    i = int(np.searchsorted(ticks, selected[0]["tick"])) - 1
    if (
        i < 0
        or selected[-1]["tick"] != ticks[-1]
        or any(r["tick"] != selected[0]["tick"] + k for k, r in enumerate(selected))
    ):
        raise ValueError("expected one continuous reverse-request interval after startup")
    target = selected[0]["target_mnm"]
    records = windows(
        np.rad2deg(dwell["theta_rad"][i:]),
        dwell["end_s"][i:],
        1000 * np.asarray(dwell["torque_nm"][i:]),
        target,
        15.0,
    )
    if not records:
        raise ValueError("there is no complete 15° mechanical interval")
    return dict(
        target_mnm=target, request=result["request"], result_sha256=sha(path), windows=records
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("result", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    a.output.write_text(json.dumps(review(a.result), indent=2, allow_nan=False) + "\n")
