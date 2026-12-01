"""Compare two closed-loop runs with an identical plant and a frozen observer calibration."""

import argparse
import csv
import json
import math
from pathlib import Path

from p7_local_field_table import sha


def read(path):
    return json.loads(path.read_bytes())


def rms(values):
    return math.sqrt(sum(x * x for x in values) / len(values))


def compare(before, after):
    pair = [read(folder / "horizon.json") for folder in (before, after)]
    protocols = [read(folder / "effective-protocol.json") for folder in (before, after)]
    first, corrected = pair
    calibration = corrected["calibration"]
    if (
        protocols[0] | {"mean_bias": calibration} != protocols[1]
        or "mean_bias" in protocols[0]
        or any(
            sha(folder / "effective-protocol.json") != r["config"]["protocol_sha256"]
            for folder, r in zip((before, after), pair, strict=True)
        )
        or any(
            v != corrected["config"][k]
            for k, v in first["config"].items()
            if k != "protocol_sha256"
        )
    ):
        raise ValueError("comparison requires identical settings except for observer bias")
    with (after / "mean-update.csv").open() as f:
        tick = int(next(csv.DictReader(f))["tick"])
    for filename in ("control.csv", "switching.csv"):
        with (before / filename).open() as a, (after / filename).open() as b:
            for left, right in zip(csv.DictReader(a), csv.DictReader(b), strict=True):
                if int(left["tick"]) == tick and int(right["tick"]) == tick:
                    break
                if left != right:
                    raise ValueError(
                        "trajectories differ before the first corrected feedback action"
                    )
            else:
                raise ValueError("missing first feedback event in plant or controller log")
    angles = [[u["end_deg"] for u in r["updates"]] for r in pair]
    windows = [[u["end_deg"] for u in r["periods"]] for r in pair]
    if angles[0] != angles[1] or windows[0] != windows[1]:
        raise ValueError("paired trajectories require matching complete angular windows")
    scores = []
    for r in pair:
        if r["metrics"]["off_ms"] is not None or abs(r["metrics"]["end_ms"] - 96) > 1e-7:
            raise ValueError("expected continuously active 96 ms trajectories")
        scores.append(
            dict(
                observer_rms_mnm=rms([u["estimate_error_mnm"] for u in r["updates"]]),
                torque_rms_mnm=rms(
                    [p["mean_mnm"] - r["metrics"]["target_mnm"] for p in r["periods"]]
                ),
                same_window_tracking_rms_mnm=rms(
                    [u["actual_mnm"] - r["metrics"]["target_mnm"] for u in r["updates"]]
                ),
                final_speed=r["metrics"]["end_speed"],
                peak_v=r["metrics"]["peak_v"],
                peak_phase_a=r["metrics"]["peak_phase_a"],
                impulse_error_mnms=r["checkpoints"][-1]["error_mnms"],
            )
        )
    return dict(
        schema="oeal.observer-bias-validation.v1",
        scores=scores,
        first_update_tick=tick,
        evidence_sha256=[sha(f / "horizon.json") for f in (before, after)],
        training_sha256=calibration["training_sha256"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["baseline", "corrected", "output"]:
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    a.output.write_text(
        json.dumps(compare(a.baseline, a.corrected), indent=2, allow_nan=False) + "\n"
    )
