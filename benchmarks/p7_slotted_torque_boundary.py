"""Bracket static torque crossings with native solves and replay the loaded C-SIL angles."""

import argparse
import errno
import hashlib
import json
import math
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import pairwise, product
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from p7_live_field_loop import write_json
from p7_live_slotted import MODEL_FILE, MODELS, POLE_PAIRS, checked
from p7_slotted_reversal_report import (
    check_field_angle,
    evaluate,
    logged_sample,
    read_point,
    solve_point,
)
from p7_slotted_start_angle_report import (
    Q_AXIS_POINTS_A,
    benchmark_protocol,
    calibrated_offset,
    controller_digest,
    phase_summary,
    preload_replay,
)

from oeal.transforms import inverse_clarke, inverse_park

ANGLES_CDEG = tuple(range(0, 101, 10))
LOADED_ANGLES_CDEG = (16, 22, 28)
GRID_KEYS = {"grid0-open": "working_torque_nm", "grid1-open": "review_torque_nm"}


def phases_at(angle, iq, zero):
    frame = zero + POLE_PAIRS * math.radians(angle / 100)
    return inverse_clarke(*inverse_park(0., iq, frame))


def point_directory(root, grid, angle, iq):
    return root / grid / f"angle-{angle:03d}" / f"q{iq:g}a"


def verified_point(root, grid, angle, iq, zero, digest):
    folder = point_directory(root, grid, angle, iq)
    record = read_point(folder, grid, digest)
    phases = phases_at(angle, iq, zero)
    if (record["relative_mechanical_deg"] != angle / 100
            or not np.allclose(record["current_abc_a"], phases, atol=1e-12, rtol=0.)):
        raise ValueError(f"unexpected position or excitation in {folder}")
    return record


def solve_batch(root, coordinates, zero, bundle, xfemm, digest, jobs):
    def capture(grid_point):
        grid, (angle, iq) = grid_point
        target = point_directory(root, grid, angle, iq)
        if target.exists():
            verified_point(root, grid, angle, iq, zero, digest)
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=f".{target.name}-", dir=target.parent) as temp:
            candidate = Path(temp) / "capture"
            solve_point(bundle, xfemm, candidate, angle / 100, phases_at(angle, iq, zero), grid)
            read_point(candidate, grid, digest)
            shutil.rmtree(candidate / "solver")
            try:
                candidate.rename(target)
            except OSError as error:
                if error.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                    raise
                verified_point(root, grid, angle, iq, zero, digest)
                return False
        return True

    with ThreadPoolExecutor(max_workers=jobs) as workers:
        new = sum(workers.map(capture, product(GRID_KEYS, coordinates)))
    print(f"{len(GRID_KEYS) * len(coordinates)} verified field points, {new} new",
          file=sys.stderr, flush=True)


def sampled_rows(root, coordinates, zero, digest):
    return [
        {"angle_cdeg": angle, "angle_deg": angle / 100, "iq_a": iq,
         **{key: verified_point(root, grid, angle, iq, zero, digest)["torque_nm"]
            for grid, key in GRID_KEYS.items()}}
        for angle, iq in coordinates
    ]


def thresholds():
    case = benchmark_protocol()
    currents = (case["iq_schedule"][-1][1], -case["reference_current_limit_a"])
    return list(product(currents, (0., -case["reversal_min_torque_nm"])))


def crossing_intervals(rows, iq, level, key):
    values = sorted((row for row in rows if row["iq_a"] == iq), key=lambda row: row["angle_cdeg"])
    return [(left, right) for left, right in pairwise(values)
            if (left[key] < level) != (right[key] < level)]


def refinement_coordinates(coarse):
    return sorted({
        (angle, iq) for iq, level in thresholds() for key in GRID_KEYS.values()
        for left, right in crossing_intervals(coarse, iq, level, key)
        for angle in range(left["angle_cdeg"] + 1, right["angle_cdeg"])
    })


def crossing_report(rows, iq, level):
    grids = {
        grid: [{"angles_deg": [left["angle_deg"], right["angle_deg"]],
                "torques_nm": [left[key], right[key]]}
               for left, right in crossing_intervals(rows, iq, level, key)]
        for grid, key in GRID_KEYS.items()
    }
    intervals = [value for cuts in grids.values() for value in cuts]
    same_direction = all(cut["torques_nm"][0] < level for cut in intervals)
    enclosure = None
    if same_direction and all(len(cuts) == 1 for cuts in grids.values()):
        enclosure = [min(cut["angles_deg"][0] for cut in intervals),
                     max(cut["angles_deg"][1] for cut in intervals)]
    return {"iq_a": iq, "threshold_nm": level, "grids": grids, "combined_interval_deg": enclosure}


def static_report(directory, zero, digest, bundle, xfemm=None, jobs=1):
    coarse = list(product(ANGLES_CDEG, Q_AXIS_POINTS_A))
    if xfemm:
        solve_batch(directory, coarse, zero, bundle, xfemm, digest, jobs)
    base = sampled_rows(directory, coarse, zero, digest)
    fine = refinement_coordinates(base)
    if xfemm:
        solve_batch(directory, fine, zero, bundle, xfemm, digest, jobs)
    refined = sampled_rows(directory, fine, zero, digest)
    rows = base + refined
    return {
        "angles_deg": [angle / 100 for angle in ANGLES_CDEG], "q_axis_a": Q_AXIS_POINTS_A,
        "coarse": base, "refined": refined, "point_count": len(rows) * len(GRID_KEYS),
        "maximum_mesh_delta_nm": max(abs(row["working_torque_nm"] - row["review_torque_nm"])
                                     for row in rows),
        "bounds": [crossing_report(rows, iq, level) for iq, level in thresholds()],
    }


def checked_loaded_score(root, run, angle, zero, digest):
    summary = run["summary"]
    provenance = json.loads((root / "provenance.json").read_text(encoding="utf-8"))
    signature = (summary["controller"], summary["pyleecan_femm_cross_check"],
                 controller_digest(root))
    if provenance["xfemm_binary_sha256"] != digest:
        raise ValueError(f"unexpected native solver in {root}")
    trace = run["switching"]
    current = [trace[f"i_{phase}_a"][-1] for phase in "abc"]
    captures = {}
    for name in ("field-final", "field-final-refined"):
        check_field_angle(root / name, summary["final_theta_rad"])
        sample = logged_sample(root / name)
        if not np.allclose(sample.current_abc_a, current, atol=1e-12, rtol=0.):
            raise ValueError(f"final mesh excitation differs from trace in {root}")
        captures[name] = sample
    score = phase_summary(run)
    case = run["protocol"]
    minimum_torque = case["reversal_min_torque_nm"]
    peak = max(score["initial_torque_nm"], max(trace["torque_nm"]))
    reversed_torque = peak > minimum_torque and score["final_torque_nm"] < -minimum_torque
    if (score["torque_reverses"] != reversed_torque
            or abs(score["final_torque_nm"] - trace["torque_nm"][-1]) > 1e-12):
        raise ValueError(f"torque reversal gate differs from the native torque trace in {root}")
    minimum_iq = case["reversal_min_sampled_iq_a"]
    iq = run["control"]["iq_end_a"]
    reversed_current = max(iq) > minimum_iq and iq[-1] < -minimum_iq
    if reversed_current != summary["checks"]["q_current_reverses"]:
        raise ValueError(f"current reversal gate differs from the control trace in {root}")
    score.update(final_review_torque_nm=captures["field-final-refined"].torque_nm,
                 angle_cdeg=angle, field_solves=summary["xfemm_solves_nominal"],
                 preload_error_v=preload_replay(run, zero)["actual_frame_error_v"])
    return score, signature


def loaded_report(roots, bundle, point, zero, digest):
    result, traces = [], []
    baseline = None
    for angle, root in roots:
        run = evaluate(root, bundle, point, benchmark_protocol(angle / 100))
        score, signature = checked_loaded_score(root, run, angle, zero, digest)
        if baseline is None:
            baseline = signature
        if signature != baseline:
            raise ValueError(f"calibrated gains or C binary differ at {angle / 100:g} deg")
        result.append(score)
        traces.append({
            "angle_cdeg": angle, "control_time_s": run["control"]["end_s"],
            "iq_a": run["control"]["iq_end_a"],
            "field_time_s": run["switching"]["end_s"], "torque_nm": run["switching"]["torque_nm"],
            "speed_rad_s": run["switching"]["speed_rad_s"], "id_a": run["switching"]["id_a"],
            "vq_v": run["applied_voltage"]["vq_v"], "heat_time_s": run["thermal"]["time_s"],
            "copper_j": run["thermal"]["copper_j"],
        })
    return result, traces, baseline[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--angle-cdeg", choices=LOADED_ANGLES_CDEG, type=int, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    for name in ("sweep", "static", "evaluate"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--baseline", type=Path, required=True)
        cmd.add_argument("--bundle", type=Path, required=True)
        cmd.add_argument("--samples", type=Path, required=True)
        if name == "sweep":
            cmd.add_argument("--xfemm", type=Path, required=True)
            cmd.add_argument("--jobs", type=int, default=1, choices=range(1, 33), metavar="1..32")
        if name == "evaluate":
            cmd.add_argument("--runs", type=Path, required=True)
            cmd.add_argument("--offset", type=Path, required=True)
            cmd.add_argument("--point", type=Path, required=True)
            cmd.add_argument("--web-output", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        write_json(args.output, benchmark_protocol(args.angle_cdeg / 100))
        return

    for grid, model_sha in MODELS.items():
        checked(args.bundle / grid / MODEL_FILE, model_sha)
    zero = calibrated_offset(args.baseline, args.bundle)
    source = json.loads((args.baseline / "provenance.json").read_text(encoding="utf-8"))
    digest = source["xfemm_binary_sha256"]
    if args.action == "sweep":
        if hashlib.sha256(args.xfemm.read_bytes()).hexdigest() != digest:
            raise ValueError("use the same XFEMM executable as the baseline")
        static = static_report(args.samples, zero, digest, args.bundle, args.xfemm, args.jobs)
    else:
        static = static_report(args.samples, zero, digest, args.bundle)
    result = {"static": static, "electrical_zero_rad": zero, "xfemm_sha256": digest}
    if args.action == "evaluate":
        intermediate = [(angle, args.runs / f"run-{angle}") for angle in LOADED_ANGLES_CDEG]
        roots = [(0, args.baseline), *intermediate, (100, args.offset)]
        loaded, traces, controller = loaded_report(roots, args.bundle, args.point, zero, digest)
        result.update(loaded=loaded, controller_library_sha256=controller,
                      protocol=benchmark_protocol())
        if args.web_output:
            data = json.dumps(dict(result, traces=traces), ensure_ascii=False, allow_nan=False,
                              separators=(",", ":"))
            args.web_output.write_text(f"window.slottedTorqueBoundary = {data};\n",
                                       encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
