"""Challenge the independent audit and compare fresh decisions with the original archive."""

import argparse
from pathlib import Path

import numpy as np
from inspect_speed import MapCheck, inspect_case
from protocol import CFG, SPEC, check, stem

# isort: split
from common import read


def mutations(folder, sources):
    table = MapCheck(sources / "plant.json.gz", CFG)
    count = 0
    for trial, changes in [
        (
            ("wrap", "speed", "lag", 2),
            [
                ("sample_s", 25e-6),
                ("encoder", 1),
                ("adc_a", -1),
                ("adc_b", 1),
                ("adc_bus", 2),
                ("seen_speed_rad_s", 0.1),
                ("ref_q_a", -0.01),
                ("u1b", 1),
                ("u2a", -1),
                ("edge_speed_rad_s", 0.02),
                ("edge_tw_c", 0.2),
                ("edge_torque_nm", 0.02),
            ],
        ),
        (
            ("reverse", "pulse", "predict", 2),
            [
                ("seen_theta_rad", 0.001),
                ("seen_iq_a", 0.002),
                ("seen_id_a", 0.01),
                ("bias_q_v", 0.002),
                ("compare_c", -1),
                ("edge_rails", 1),
            ],
        ),
    ]:
        with np.load(folder / (stem(trial) + ".npz"), allow_pickle=False) as source:
            z = dict(source)
        inspect_case(z, trial, table)
        for key, delta in changes:
            altered = {**z, key: z[key].copy()}
            altered[key][40] += delta
            try:
                inspect_case(altered, trial, table)
            except ValueError:
                count += 1
                continue
            raise AssertionError("accepted changed " + key)
    print("Rejected", count, "independent channel changes")


def compare(original, fresh):
    for a, b in zip(original["cases"], fresh["cases"], strict=True):
        name = a["trace"]
        for key in (
            "trace",
            "status",
            "joint_pass",
            "phase_review_pass",
            "pulse_pass",
            "recovery_pass",
            "speed_pass",
        ):
            check(a.get(key) == b.get(key), f"{name} {key}")
        if a["status"] != "complete":
            continue
        for metric, limit in [
            ("peak_phase_a", 0.008),
            ("ripple_late_a", 0.008),
            ("speed_rms_rad_s", 0.02),
            ("speed_peak_rad_s", 0.02),
            ("tail_q_a", 0.008),
            ("max_feedback_error_a", 0.008),
            ("recovery_s", CFG["period_s"] + 1e-12),
        ]:
            if a.get(metric) is None:
                check(b.get(metric) is None, name + " censoring changed")
            else:
                check(
                    b.get(metric) is not None and abs(a[metric] - b[metric]) <= limit,
                    f"{name} {metric}",
                )
    print("Rebuilt decisions and metrics agree")


def parent_check(folder, parent):
    for name in ("forward", "reverse"):
        for n in (1, 2):
            trial = name, "pulse", "ideal", n
            target = SPEC["fixtures"][name]["pulse_a"]
            old = parent / f"{name}_{target:+.2f}A_hu_bias_return_n{n}_500ns.npz"
            with (
                np.load(old, allow_pickle=False) as z,
                np.load(folder / (stem(trial) + ".npz"), allow_pickle=False) as current,
            ):
                for key in z.files:
                    check(np.array_equal(z[key], current[key]), f"parent signal changed: {key}")
    print("All original channels match four parent pulses")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--sources", type=Path, default=Path.cwd())
    parser.add_argument("--expected", type=Path)
    parser.add_argument("--parent", type=Path)
    args = parser.parse_args()
    mutations(args.results, args.sources.resolve())
    if args.expected:
        compare(read(args.expected / "report.json"), read(args.results / "report.json"))
    if args.parent:
        parent_check(args.results, args.parent)
