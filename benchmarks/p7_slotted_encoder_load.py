"""Screen and replay the load thresholds for equal encoder-error exposures."""

import argparse
import json
import math
from pathlib import Path

from p7_live_field_loop import write_json
from p7_slotted_encoder_timing import PROFILES, timing_protocol


def load_label(profile, load_mnm):
    return f"{profile}-{load_mnm}"


def load_protocol(scan, profile, load_mnm):
    case = timing_protocol(scan, profile, match_applied=True)
    case["load_schedule"][-1][1] = load_mnm / 1000
    return case


def screen(scan, archived):
    """Hold the electromagnetic and viscous integrals fixed at the archived load."""
    case = timing_protocol(scan, "early", match_applied=True)
    load_tick, anchor_load_nm = case["load_schedule"][-1]
    post_load_s = (case["control_ticks"] - load_tick) * case["sample_period_s"]
    slope = post_load_s / case["rotor_inertia_kg_m2"]
    profiles = {}
    for name in PROFILES:
        anchor = next(row for row in archived["cases"] if row["name"] == f"{name}-1")
        if anchor["load_nm"] != anchor_load_nm:
            raise ValueError("the screening anchor differs from the frozen reference load")
        baseline = anchor["speed_change_after_load_rad_s"]
        crossing_mnm = 1000 * (anchor_load_nm + baseline / slope)
        lower, upper = math.floor(crossing_mnm), math.ceil(crossing_mnm)
        if lower == upper:
            lower, upper = lower - 1, upper + 1
        profiles[name] = {
            "anchor_speed_rad_s": baseline,
            "crossing_mnm": crossing_mnm,
            "loads_mnm": [lower, upper],
        }
    return {
        "anchor_load_mnm": round(anchor_load_nm * 1000),
        "observation_after_load_s": post_load_s,
        "speed_slope_rad_s_per_nm": -slope,
        "profiles": profiles,
    }


def prepare(args):
    archived = json.loads(args.anchor_report.read_text(encoding="utf-8"))
    plan = screen(args.scan, archived)
    args.output.mkdir(parents=True, exist_ok=True)
    for profile, row in plan["profiles"].items():
        for load in row["loads_mnm"]:
            write_json(args.output / f"{load_label(profile, load)}.json",
                       load_protocol(args.scan, profile, load))
    write_json(args.output / "plan.json", plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan", type=Path, required=True)
    parser.add_argument("--anchor-report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    prepare(parser.parse_args())


if __name__ == "__main__":
    main()
