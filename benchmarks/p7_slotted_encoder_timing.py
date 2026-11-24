"""Prepare timed encoder underread cases and replay their switched-field evidence."""

import argparse
from pathlib import Path

from p7_live_field_loop import write_json
from p7_slotted_torque_disturbance_report import disturbance_protocol

PROFILES = ("early", "late")


def timing_protocol(scan, name):
    case = disturbance_protocol(scan, "light-load")
    load_tick = case["load_schedule"][-1][0]
    case.pop("sensor_mechanical_bias_deg")
    outer = (-.027, -.003) if name == "early" else (-.003, -.027)
    samples = [-.015] * load_tick + [outer[0]] * 3 + [-.015] * 3 + [outer[1]] * 3
    if len(samples) != case["control_ticks"]:
        raise ValueError("the timing trial needs three three-tick blocks after the load step")
    case["sensor_mechanical_bias_samples_deg"] = samples
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan", type=Path, required=True)
    parser.add_argument("--case", choices=PROFILES, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_json(args.output, timing_protocol(args.scan, args.case))


if __name__ == "__main__":
    main()
