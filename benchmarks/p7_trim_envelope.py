"""Select a tested current limit on the nominal run under a cycle-torque error budget."""

import argparse
import hashlib
import json
import math
from pathlib import Path


def pareto(rows):
    """Keep the nondominated options for terminal impulse and cycle torque RMS."""
    costs = [
        (abs(r["scores"]["final_error_mnms"]), r["scores"]["torque_tracking_rms_mnm"]) for r in rows
    ]
    return [not any(a <= x and b <= y and (a < x or b < y) for a, b in costs) for x, y in costs]


def choose(rows, budget_pct):
    if not math.isfinite(budget_pct) or budget_pct < 0:
        raise ValueError("torque budget must be finite and nonnegative")
    base = next(r for r in rows if r["cap_a"] == 0)
    bound = base["scores"]["torque_tracking_rms_mnm"] * (1 + budget_pct / 100)
    passed = [
        r
        for r in rows
        if r["scores"]["torque_tracking_rms_mnm"] <= bound + 1e-12
        and r["scores"]["off_ms"] is None
        and r["scores"]["peak_phase_a"] <= 0.95
        and r["scores"]["peak_v"] <= 16
    ]
    if not passed:
        raise ValueError("no eligible simulated current limit")
    return min(passed, key=lambda r: (abs(r["scores"]["final_error_mnms"]), r["cap_a"]))


def study(paths, budget_pct):
    groups = {}
    seen = set()
    protocols = {}
    common_plant = None
    for path in paths:
        data = json.loads(path.read_bytes())
        c = data["config"]
        if (
            data["schema"] != "oeal.impulse-feedback.v1"
            or c["field_substeps"] != 1
            or data["load_scale"] != 1
        ):
            raise ValueError("expected standard-step, matched-load impulse runs")
        if data["gain"] and (data["gain"] != 65 or data["enable_ms"] != 76):
            raise ValueError("observer feedback must use G=65 and a 76 ms enable delay")
        cap = data.get("trim_limit_a", 0.2) if data["gain"] else 0
        key = round(c["initial_angle_deg"], 8), c["load_nm"]
        raw_protocol = path.with_name("effective-protocol.json").read_bytes()
        if hashlib.sha256(raw_protocol).hexdigest() != c["protocol_sha256"]:
            raise ValueError("source protocol hash mismatch")
        case = json.loads(raw_protocol)
        if (
            cap != (case.get("impulse_trim_limit_a", 0.2) if data["gain"] else 0)
            or data["gain"] != case.get("impulse_gain_a_per_nms", 0)
            or data["enable_ms"] != case.get("impulse_enable_ms", 0)
            or data["load_scale"] != case.get("impulse_load_scale", 1)
        ):
            raise ValueError("control settings disagree with effective protocol")
        for field in (
            "impulse_trim_limit_a",
            "impulse_gain_a_per_nms",
            "impulse_enable_ms",
            "impulse_load_scale",
        ):
            case.pop(field, None)
        if case != protocols.setdefault(key, case):
            raise ValueError("paired physical protocols differ")
        plant = {
            k: v
            for k, v in c.items()
            if k not in ("protocol_sha256", "initial_angle_deg", "load_nm")
        }
        if common_plant is None:
            common_plant = plant
        elif common_plant != plant:
            raise ValueError("physical model or protection settings differ across runs")
        if (key, cap) in seen:
            raise ValueError("duplicate operating point and current limit")
        seen.add((key, cap))
        groups.setdefault(key, []).append(
            dict(cap_a=cap, scores=data["scores"], protocol_sha256=c["protocol_sha256"])
        )
    nominal = groups[(0.28, 0.042)]
    caps = sorted(r["cap_a"] for r in nominal)
    if caps[0] != 0:
        raise ValueError("missing feedback-off reference")
    locked = choose(nominal, budget_pct)["cap_a"]
    output = []
    for (angle, load), rows in sorted(groups.items()):
        rows.sort(key=lambda r: r["cap_a"])
        if [r["cap_a"] for r in rows] != caps:
            raise ValueError("operating points must share the complete tested limit grid")
        for r, p in zip(rows, pareto(rows), strict=True):
            r["pareto"] = p
            r["torque_change_pct"] = 100 * (
                r["scores"]["torque_tracking_rms_mnm"]
                / rows[0]["scores"]["torque_tracking_rms_mnm"]
                - 1
            )
        output.append(dict(angle=angle, load=load, rows=rows))
    return dict(
        schema="oeal.trim-envelope.v1",
        budget_pct=budget_pct,
        locked_cap_a=locked,
        caps_a=caps,
        points=output,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports", type=Path, nargs="+")
    p.add_argument("--budget-pct", type=float, default=25)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    args.output.write_text(
        json.dumps(study(args.reports, args.budget_pct), indent=2, allow_nan=False) + "\n"
    )
