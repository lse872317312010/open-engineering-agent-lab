"""Read raw FEMM output, audit the fixed sweep and recompute the signed work."""

import argparse
import csv
import json
import math
from pathlib import Path

from energy import audit as field_balance
from harmonics import check_scale, is_sha, parse_log, read
from native import KIT_SHA, MOTOR_SHA, POINTS, TABLE_SHA, digest, query, require
from scipy.interpolate import CubicSpline

# The 91 zero-current nodes extracted by key from the #144 table, not resampled.
MAP_CSV = "ce317382f46c6b61c44bfe6a9f9fc88d7cbe183dd7c55c43781d06cbd69553a4"
REFERENCE_SOLVER = "cb99d77c71d70b3ebac0e25cea03bfc27accb6d374ac3363fad4d78c3fe64d10"


def read_map(root):
    path = root / "map.csv"
    require(digest(read(path)) == MAP_CSV, "wrong table projection")
    with path.open(encoding="ascii", newline="") as stream:
        return [float(r["map_torque_nm"]) for r in csv.DictReader(stream)]


def read_native(root):
    with (root / "runs.csv").open(encoding="ascii", newline="") as stream:
        entries = list(csv.reader(stream))
    require(
        entries
        and entries[0]
        == ["index", "solved_angle_deg", "query_sha256", "log_sha256", "solution_sha256"],
        "index header",
    )
    require(len(entries) == POINTS + 1, "incomplete or duplicate point")
    require(
        {p.name for p in root.glob("*.log")} == {f"{i:03d}.log" for i in range(POINTS)},
        "unexpected log set",
    )
    points = []
    for index, row in enumerate(entries[1:]):
        require(len(row) == 5 and row[0] == str(index), "point order or duplication")
        require(float(row[1]) == 22.5 + index / 2, "wrong solved angle")
        path = root / f"{index:03d}.log"
        require(path.is_file() and not path.is_symlink(), "expected regular file")
        raw = read(path)
        require(row[2] == digest(query(index)), "query mismatch")
        require(row[3] == digest(raw), "solver log mismatch")
        require(is_sha(row[4]), "invalid solution digest")
        points.append(parse_log(raw, index))
    require(len({row[4] for row in entries[1:]}) == POINTS, "reused solution")
    require(max(abs(p.gap) for p in points) > 0, "silent gap torque channel")
    return points


def work(values):
    """Uniform mechanical grid from 0 through 90 degrees, endpoints at half weight."""
    step = (math.pi / 2) / (len(values) - 1)
    return step * (math.fsum(values[1:-1]) + 0.5 * (values[0] + values[-1]))


def measures(values):
    require(len(values) in (91, 181) and all(map(math.isfinite, values)), "grid or torque")
    forward = work(values)
    angles = [math.radians(90 * i / (len(values) - 1)) for i in range(len(values))]
    reverse = math.fsum(
        0.5 * (values[i] + values[i - 1]) * (angles[i - 1] - angles[i])
        for i in range(len(values) - 1, 0, -1)
    )
    require(abs(forward + reverse) <= 1e-12, "signed reversal")
    return dict(
        work_j=forward,
        reverse_j=reverse,
        mean_nm=forward / (math.pi / 2),
        peak_abs_nm=max(map(abs, values)),
        seam_nm=values[-1] - values[0],
    )


def audit(root):
    names = {"runs.csv", "origin.json", "map.csv", "scale", "energy"} | {
        f"{i:03d}.log" for i in range(POINTS)
    }
    require(
        {p.name for p in root.iterdir()} - {"report.json"} == names
        and not any(p.is_symlink() for p in root.iterdir()),
        "unexpected sweep contents",
    )
    raw_origin = read(root / "origin.json")
    origin = json.loads(raw_origin)
    require(is_sha(origin.get("solver_sha256")), "solver identity")
    expected = dict(
        source_kit_sha256=KIT_SHA,
        table_sha256=TABLE_SHA,
        motor_sha256=MOTOR_SHA,
        solver_sha256=origin["solver_sha256"],
        level="model_simulated",
        map_csv_sha256=MAP_CSV,
    )
    require(
        raw_origin.decode("ascii") == json.dumps(expected, indent=2) + "\n", "invalid origin record"
    )
    table = read_map(root)
    base = measures(table)
    adjusted = table.copy()
    adjusted[0] = adjusted[-1] = 0.5 * (table[0] + table[-1])
    spline = CubicSpline(range(91), adjusted, bc_type="periodic")
    integral = math.radians(spline.integrate(0, 90))
    interpolation_delta = integral - base["work_j"]
    native = read_native(root)
    block = [p.block for p in native]
    gap = [p.gap for p in native]
    controls = check_scale(root, native)
    coarse = {key: measures(v[::2]) for key, v in (("block", block), ("gap", gap))}
    fine = {key: measures(v) for key, v in (("block", block), ("gap", gap))}
    error = max(abs(t - b) for t, b in zip(table, block[::2], strict=True))
    block_delta = fine["block"]["work_j"] - coarse["block"]["work_j"]
    gap_delta = fine["gap"]["work_j"] - coarse["gap"]["work_j"]
    reduction = all(
        abs(g["gap"]["work_j"]) <= 0.1 * abs(g["block"]["work_j"]) for g in (coarse, fine)
    )
    stable = abs(block_delta) < 0.1 * abs(coarse["block"]["work_j"])
    return dict(
        schema="oeal.zero-current-work.v1",
        origin=origin,
        native_count=len(native),
        index_sha256=digest((root / "runs.csv").read_bytes()),
        harmonic_mesh_counts=sorted([list(v) for v in {r.mesh for r in native}]),
        harmonic_gap_max_error_nm=max(abs(p.gap - p.harmonic_gap) for p in native),
        matches_reference_binary=origin["solver_sha256"] == REFERENCE_SOLVER,
        scale=controls,
        field_energy=field_balance(root, native),
        table=base,
        periodic_cubic_j=integral,
        interpolation_delta_j=interpolation_delta,
        grid_1_deg=coarse,
        grid_half_deg=fine,
        block_minus_map_peak_abs_nm=error,
        block_change_j=block_delta,
        gap_change_j=gap_delta,
        screens=dict(
            scale_cancels_all_four=all(x["scale_cancels"] for x in controls["controls"]),
            table_reproduces_bias=abs(base["work_j"] + 0.003136069) <= 1e-9
            and abs(interpolation_delta) <= 1e-12,
            block_matches_map=error <= 1e-6,
            block_step_change_below_tenth=stable,
            gap_at_most_tenth_both_grids=reduction,
            extraction_sensitive=error <= 1e-6 and stable and reduction,
        ),
    )


def check(root, publish=False):
    report = audit(root)
    text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    path = root / "report.json"
    if publish:
        with path.open("x", encoding="ascii", newline="\n") as stream:
            stream.write(text)
    else:
        require(
            not path.is_symlink() and path.read_text(encoding="ascii") == text,
            "summary differs from recomputation",
        )
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument("--publish", action="store_true", help="write a new summary once")
    options = cli.parse_args()
    print(json.dumps(check(options.directory, options.publish), indent=2, allow_nan=False))
