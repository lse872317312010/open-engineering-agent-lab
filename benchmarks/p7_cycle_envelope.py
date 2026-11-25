"""Quasistatic iq allocation for a checked full electric cycle of the native SPMSM model."""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

from oeal.transforms import inverse_clarke, inverse_park

PHASE_PAIRS = ((0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1))
AXIS = np.array([-1.0, 0.0, 1.0])
PERIOD_DEG = 90.0


def windows(voltage, bus, current_limit):
    """Intersect the six line-voltage half spaces with the two affine current segments."""
    intervals = []
    for k in range(2):
        lo, hi = max(AXIS[k], -current_limit), min(AXIS[k + 1], current_limit)
        for a, b in PHASE_PAIRS:
            start = voltage[k, a] - voltage[k, b]
            slope = (voltage[k + 1, a] - voltage[k + 1, b]) - start
            if abs(slope) < 1e-12:
                if start > bus + 1e-12:
                    lo, hi = 1.0, -1.0
                    break
                continue
            edge = AXIS[k] + (bus - start) / slope
            if slope > 0:
                hi = min(hi, edge)
            else:
                lo = max(lo, edge)
        if lo <= hi:
            intervals.append((k, float(lo), float(hi)))
    return intervals


class CycleEnvelope:
    def __init__(self, data):
        self.coeff = np.asarray(data["coefficients"], dtype=float)
        if (
            data["schema"] != "oeal.cycle-envelope.v1"
            or data["pole_pairs"] != 4
            or data["step_deg"] != 0.5
            or self.coeff.shape != (4, 180, 3, 4)
            or not np.isfinite(self.coeff).all()
            or not data["seam"]["passed"]
        ):
            raise ValueError("invalid full-cycle envelope")
        self.zero = data["electrical_zero_rad"]
        self.mesh = data["model_sha256"]
        self.resistance = data["resistance_ohm"]

    def nodes(self, angle):
        pos = (angle % PERIOD_DEG) * 2
        idx = min(179, int(pos))
        dx = math.radians(0.5 * (pos - idx))
        a, b, c, d = self.coeff[:, idx]
        vals = ((a * dx + b) * dx + c) * dx + d
        deriv = (3 * a * dx + 2 * b) * dx + c
        return vals, deriv

    def sample(self, angle, q):
        if not -1 <= q <= 1:
            raise ValueError("iq outside characterized range")
        val, slope = self.nodes(angle)
        k = 0 if q < 0 else 1
        frac = q - AXIS[k]
        return (val[k] + frac * (val[k + 1] - val[k]), slope[k] + frac * (slope[k + 1] - slope[k]))

    def command(self, angle, target, speed, bus, limit=1.0, resistance=None, *, transition=None):
        r = self.resistance if resistance is None else resistance
        if (
            not np.isfinite([angle, target, speed, bus, limit, r]).all()
            or bus <= 0
            or not 0 <= limit <= 1
            or r <= 0
        ):
            raise ValueError("invalid envelope operating point")
        vals, deriv = self.nodes(angle)
        frame = self.zero + 4 * math.radians(angle % PERIOD_DEG)
        unit = np.asarray(inverse_clarke(*inverse_park(0.0, 1.0, frame)))
        volts = speed * deriv[:, 1:] + r * AXIS[:, None] * unit
        if transition is not None:
            anchor, duration = transition
            if not -1 <= anchor <= 1 or not math.isfinite(duration) or duration <= 0:
                raise ValueError("invalid current transition")
            k = int(anchor >= 0)
            anchor_flux = vals[k, 1:] + (anchor - AXIS[k]) * (vals[k + 1, 1:] - vals[k, 1:])
            volts += (vals[:, 1:] - anchor_flux) / duration
        torque = vals[:, 0]
        intervals = windows(volts, bus, limit)
        if not intervals:
            return dict(
                status="no_voltage_window",
                iq_a=None,
                applied_nm=None,
                min_nm=None,
                max_nm=None,
                required_v=None,
                intervals=[],
            )
        candidates, extrema = [], []
        for k, lo, hi in intervals:
            slope = torque[k + 1] - torque[k]
            q = AXIS[k] + (target - torque[k]) / slope if abs(slope) > 1e-15 else 0.0
            q = float(np.clip(q, lo, hi))
            got = torque[k] + slope * (q - AXIS[k])
            extrema.extend(torque[k] + slope * (x - AXIS[k]) for x in (lo, hi))
            candidates.append((abs(got - target), abs(q), q, float(got), k))
        error, _, q, got, k = min(candidates)
        u = volts[k] + (q - AXIS[k]) * (volts[k + 1] - volts[k])
        return dict(
            status="within" if error < 1e-10 else "clipped",
            iq_a=q,
            applied_nm=got,
            min_nm=float(min(extrema)),
            max_nm=float(max(extrema)),
            required_v=float(np.ptp(u)),
            intervals=[(lo, hi) for _, lo, hi in intervals],
        )


def build(captures):
    raw = json.loads(captures.read_text())
    pts = [p for p in raw["points"] if p["group"] == "table"]
    coords = [(i * 0.5, q) for i in range(181) for q in AXIS]
    if [(p["angle_deg"], p["iq_a"]) for p in pts] != coords:
        raise ValueError("incomplete native field grid")
    values = np.asarray([[p["torque_nm"], *p["flux_abc_wb"]] for p in pts]).reshape(181, 3, 4)
    diff = abs(values[0] - values[-1])
    seam = dict(torque_mnm=float(diff[:, 0].max() * 1000), flux_mwb=float(diff[:, 1:].max() * 1000))
    seam["passed"] = seam["torque_mnm"] <= 8 and seam["flux_mwb"] <= 0.15
    if not seam["passed"]:
        raise ValueError(f"full-cycle seam cannot be joined: {seam}")
    values[0] = values[-1] = 0.5 * (values[0] + values[-1])
    spline = CubicSpline(np.deg2rad(np.arange(181) * 0.5), values, axis=0, bc_type="periodic")
    data = dict(
        schema="oeal.cycle-envelope.v1",
        pole_pairs=4,
        step_deg=0.5,
        electrical_zero_rad=raw["electrical_zero_rad"],
        model_sha256=raw["model_sha256"],
        resistance_ohm=raw["resistance_ohm"],
        seam=seam,
        coefficients=spline.c.tolist(),
    )
    env = CycleEnvelope(data)
    groups = {
        k: [p for p in raw["points"] if p["group"] == k]
        for k in ("check", "left", "right", "refined")
    }
    checks = []
    for p, left, right in zip(groups["check"], groups["left"], groups["right"], strict=True):
        angle, q = p["angle_deg"], p["iq_a"]
        val, deriv = env.sample(angle, q)
        assert left["iq_a"] == right["iq_a"] == q and abs(left["angle_deg"] - angle + 0.05) < 1e-12
        assert abs(right["angle_deg"] - angle - 0.05) < 1e-12
        exact = (np.array(right["flux_abc_wb"]) - left["flux_abc_wb"]) / math.radians(0.1)
        mesh = next(
            (a for a in groups["refined"] if a["angle_deg"] == angle and a["iq_a"] == q), None
        )
        checks.append(
            dict(
                angle_deg=angle,
                iq_a=q,
                native_nm=p["torque_nm"],
                predicted_nm=val[0],
                torque_mnm=1000 * abs(val[0] - p["torque_nm"]),
                flux_mwb=1000 * max(abs(val[1:] - p["flux_abc_wb"])),
                line_voltage_v=float(np.ptp(20 * (deriv[1:] - exact))),
                refined_delta_mnm=1000 * abs(p["torque_nm"] - mesh["torque_nm"]) if mesh else None,
            )
        )
    limits = dict(torque_mnm=8.0, flux_mwb=0.15, line_voltage_v=0.10, refined_delta_mnm=8.0)
    worst = {k: max(p[k] for p in checks if p[k] is not None) for k in limits}
    data["validation"] = dict(
        rows=checks,
        limits=limits,
        worst=worst,
        passed=all(worst[k] <= v for k, v in limits.items()),
    )
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = build(args.captures)
    args.output.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n")
