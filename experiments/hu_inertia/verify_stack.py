"""Negative controls and cross-run comparisons for the segmented rotor."""

import argparse
from pathlib import Path

import numpy as np
from audit_design import MapCheck, audit
from design import CFG, check, extension, read, stem


def mutations(folder, sources):
    report = read(folder / "report.json")
    t = list(extension(report["chosen"]))[2]
    table = MapCheck(sources / "plant.json.gz", CFG)
    with np.load(folder / (stem(t) + ".npz"), allow_pickle=False) as record:
        z = dict(record)
    audit(z, t, table)
    changes = {
        "noise_a": 1,
        "noise_encoder": 1,
        "load_nm": 0.004,
        "adc_b": 1,
        "encoder": 1,
        "seen_speed_rad_s": 0.001,
        "feedforward_nm": 0.005,
        "u2a": 1,
        "compare_b": 1,
        "edge_ia_a": 0.002,
        "edge_torque_nm": 0.002,
        "edge_flux_alpha_wb": 1e-5,
        "edge_speed_rad_s": 0.002,
        "edge_vdc_v": 0.004,
        "edge_tw_c": 0.01,
    }
    for key, delta in changes.items():
        altered = {**z, key: z[key].copy()}
        # After the 41 ms screen, in the load-pulse interval.
        j = 1400
        if key.startswith("edge_"):
            j = int(np.searchsorted(z["edge_half"], 2 * j))
        elif key.startswith("compare"):
            j *= 2
        altered[key][j] += delta
        try:
            audit(altered, t, table)
        except ValueError:
            continue
        raise AssertionError("accepted corruption " + key)
    print("Rejected", len(changes), "altered holdout channels")


def check_windows(folder):
    report = read(folder / "report.json")
    for row in report["cases"]:
        with np.load(folder / row["trace"], allow_pickle=False) as z:
            t = z["edge_end_s"]
            ends = np.r_[np.flatnonzero(np.diff(z["edge_half"] // 2)), len(t) - 1]
            error = z["edge_speed_rad_s"][ends][620:] + 10
            # Sliding windows by direct enumeration, including the first and last.
            values = np.array(
                [np.linalg.norm(error[k : k + 200]) / np.sqrt(200) for k in range(len(error) - 199)]
            )
            check(abs(max(values) - row["worst_rms_rad_s"]) < 1e-12, "rolling RMS")
            check(len(values) == row["windows"], "window count")
            check(abs(max(abs(error)) - row["worst_peak_rad_s"]) < 1e-12, "speed peak")
            check(abs(t[ends[620]] - 0.03105) < 1e-14, "first scored endpoint")
            if row["extended_pass"] is not None:
                check(len(values) == 3201 and abs(t[-1] - 0.201) < 1e-14, "extended timing")
    print("Verified all RMS and peak windows independently")


def compare(folder, expected):
    a = read(folder / "report.json")
    b = read(expected / "report.json")
    for key in ("key", "policy", "mass_kg", "packets"):
        check(a["chosen"][key] == b["chosen"][key], "selection changed")
    for x, y in zip(a["cases"], b["cases"], strict=True):
        for k in (
            "trace",
            "policy",
            "event",
            "monotone",
            "joint_pass",
            "extended_pass",
            "speed_pass",
            "phase_review_pass",
        ):
            check(x[k] == y[k], k + " differs in " + x["trace"])
        for k, tol in (
            ("speed_rms_rad_s", 0.02),
            ("speed_peak_rad_s", 0.02),
            ("peak_phase_a", 0.008),
            ("worst_rms_rad_s", 0.02),
            ("worst_peak_rad_s", 0.02),
            ("late_deg", 0.25),
        ):
            check(abs(x[k] - y[k]) <= tol, k + " differs in " + x["trace"])
    print("Replay matched selection, motion, verdicts and tolerances")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--sources", type=Path, default=Path.cwd())
    cli.add_argument("--expected", type=Path)
    a = cli.parse_args()
    check_windows(a.folder)
    if a.expected:
        compare(a.folder, a.expected)
    else:
        mutations(a.folder, a.sources)
