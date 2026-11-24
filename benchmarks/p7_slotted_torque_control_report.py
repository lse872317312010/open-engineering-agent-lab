"""Prepare the public slotted motor's measured-table reverse torque reference."""

import argparse
import hashlib
import json
from pathlib import Path

from p7_live_field_loop import write_json
from p7_slotted_start_angle_report import benchmark_protocol
from p7_slotted_torque_reference import ReverseTorqueReference

ADAPTED_CDEG = (22, 28)
TARGET_TORQUE_NM = -.12


def protocol_from_scan(scan, angle_cdeg):
    static_bytes = scan.read_bytes()
    field = json.loads(static_bytes)["static"]
    angles = sorted(field["angles_deg"])
    currents = sorted(field["q_axis_a"])
    rows = {(row["angle_deg"], row["iq_a"]):
            max(row["working_torque_nm"], row["review_torque_nm"]) for row in field["coarse"]}
    if len(rows) != len(angles) * len(currents) or len(rows) != len(field["coarse"]):
        raise ValueError("the source torque table must have one dual-mesh value per coordinate")
    config = {
        "target_torque_nm": TARGET_TORQUE_NM,
        "mechanical_angles_deg": angles,
        "iq_axis_a": currents,
        "upper_torque_nm": [[rows[angle, iq] for iq in currents] for angle in angles],
        "source_static_sha256": hashlib.sha256(static_bytes).hexdigest(),
    }
    protocol = benchmark_protocol(angle_cdeg / 100)
    ReverseTorqueReference(config, protocol["reference_current_limit_a"])
    return dict(protocol, reverse_torque_map=config)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--static-scan", type=Path, required=True)
    prepare.add_argument("--angle-cdeg", type=int, choices=ADAPTED_CDEG, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_json(args.output, protocol_from_scan(args.static_scan, args.angle_cdeg))


if __name__ == "__main__":
    main()
