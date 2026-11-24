"""Freeze and replay the public slotted motor's sensor and load disturbances."""

import argparse
from pathlib import Path

from p7_live_field_loop import write_json
from p7_slotted_torque_control_report import protocol_from_scan

ANGLE_CDEG = 28
CASES = {
    "angle-bias": (-.03, .05, -.12),
    "light-load": (0., .04, -.12),
    "combined": (-.03, .04, -.12),
    "reserve": (-.03, .04, -.14),
}


def disturbance_protocol(scan, name):
    case = protocol_from_scan(scan, ANGLE_CDEG)
    if name == "nominal":
        return case
    bias, load, target = CASES[name]
    case["sensor_mechanical_bias_deg"] = bias
    case["load_schedule"][-1][1] = load
    case["reverse_torque_map"]["target_torque_nm"] = target
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--static-scan", type=Path, required=True)
    prepare.add_argument("--case", choices=tuple(CASES), required=True)
    prepare.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_json(args.output, disturbance_protocol(args.static_scan, args.case))


if __name__ == "__main__":
    main()
