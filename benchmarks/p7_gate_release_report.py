"""Report paired powered and all-gates-off drive histories on their native dwell clocks."""

import argparse
import bisect
import csv
import gzip
import hashlib
import json
import math
import shutil
from itertools import pairwise
from pathlib import Path

CASES = ((0.28, 0.042), (5.28, 0.084), (7.78, 0.063), (10.28, 0.042), (3.0, 0.075), (8.5, 0.05))
EDGE, END, START = 0.094, 0.104, 0.0935
TOL = 1e-10
WAVE = {
    "ms": "end_s",
    "ia_a": "i_a_a",
    "ib_a": "i_b_a",
    "ic_a": "i_c_a",
    "bus_v": "bus_v",
    "torque_mnm": "torque_nm",
    "speed_rad_s": "speed_rad_s",
    "bridge_a": "bridge_a",
    "discharge_a": "discharge_a",
}
ENERGY = (
    "bridge_j",
    "discharge_j",
    "capacitor_j",
    "esr_j",
    "source_j",
    "source_r_j",
    "sink_j",
    "sink_r_j",
)
COLUMNS = (*WAVE.values(), "dwell_s", "bus_start_v", "theta_rad", *ENERGY)


def raw_rows(folder, release):
    saved = folder / "endpoints.csv.gz"
    if saved.exists():
        with gzip.open(saved, "rt") as f:
            yield from csv.DictReader(f)
    else:
        names = ("switching.csv", "freewheel.csv") if release else ("switching.csv",)
        for n in names:
            with (folder / n).open() as f:
                for r in csv.DictReader(f):
                    if float(r["end_s"]) >= START - TOL:
                        yield r


def path_data(folder, release, compact):
    rows = [{k: float(r[k]) for k in COLUMNS} for r in raw_rows(folder, release)]
    ts = [r["end_s"] for r in rows]
    if (
        len(ts) < 2
        or abs(ts[0] - START) > TOL
        or abs(ts[-1] - END) > TOL
        or any(not math.isfinite(v) for r in rows for v in r.values())
        or any(
            b <= a or abs(b - a - r["dwell_s"]) > TOL
            for (a, b), r in zip(pairwise(ts), rows[1:], strict=True)
        )
    ):
        raise ValueError("incomplete or discontinuous native dwell history")
    edge = bisect.bisect_left(ts, EDGE - TOL)
    if abs(ts[edge] - EDGE) > TOL:
        raise ValueError("gate boundary missing")
    if compact is not None:
        dest = compact / folder.name
        dest.mkdir(parents=True, exist_ok=True)
        with gzip.open(dest / "endpoints.csv.gz", "wt", compresslevel=6) as f:
            w = csv.DictWriter(f, COLUMNS)
            w.writeheader()
            w.writerows(rows)
        for n in ("effective-protocol.json", "startup.json"):
            shutil.copyfile(folder / n, dest / n)
    return rows, edge


def envelope_indices(rows, edge):
    """Keep actual endpoints nearest each grid time, plus the release microtransient and extrema."""
    ts = [r["end_s"] for r in rows]
    keep = {0, edge, len(rows) - 1}
    for i in range(round((END - START) / 0.00005) + 1):
        t = START + i * 0.00005
        j = min(bisect.bisect_left(ts, t), len(ts) - 1)
        keep.add(min([max(0, j - 1), j], key=lambda n: abs(ts[n] - t)))
    keep.update(i for i in range(edge + 1, len(rows)) if ts[i] <= EDGE + 0.000125 + TOL)
    for key in list(WAVE.values())[1:]:
        for choose in (min, max):
            keep.add(choose(range(edge, len(rows)), key=lambda i: rows[i][key]))
    for choose in (min, max):
        keep.add(choose(range(edge + 1, len(rows)), key=lambda i: rows[i]["bus_start_v"]))
    return sorted(keep)


def metrics(rows, edge):
    initial, last = rows[edge], rows[-1]
    tail = rows[edge:]
    magnitude = [max(abs(r[f"i_{p}_a"]) for p in "abc") for r in tail]
    last_high = next((i for i in reversed(range(len(tail))) if magnitude[i] > 0.001), None)
    peak_v, peak_ms, side = max(
        [(r["bus_v"], 1000 * r["end_s"], "end") for r in tail]
        + [(r["bus_start_v"], 1000 * (r["end_s"] - r["dwell_s"]), "start") for r in tail[1:]],
        key=lambda event: event[0],
    )
    last_not_below = next((i for i in reversed(range(len(tail))) if magnitude[i] >= 0.001), -1)
    settled = last_not_below + 1
    counts = {k: 1000 * (last[k] - initial[k]) for k in ENERGY}
    residual = (
        counts["source_j"]
        - counts["source_r_j"]
        - counts["bridge_j"]
        - counts["discharge_j"]
        - counts["esr_j"]
        - counts["sink_j"]
        - counts["sink_r_j"]
        - counts["capacitor_j"]
    )
    if abs(residual) > 1e-6:
        raise ValueError("post-boundary DC energy ledger does not close")
    return dict(
        peak_phase_a=max(magnitude),
        peak_bus_v=peak_v,
        peak_bus_ms=peak_ms,
        peak_bus_side=side,
        cut_bus_left_v=initial["bus_v"],
        cut_bus_right_v=tail[1]["bus_start_v"],
        settled_below_1ma_ms=(
            1000 * (tail[settled]["end_s"] - initial["end_s"]) if settled < len(tail) else None
        ),
        end_phase_a=magnitude[-1],
        end_bus_v=last["bus_v"],
        end_speed_rad_s=last["speed_rad_s"],
        shaft_travel_deg=math.degrees(last["theta_rad"] - initial["theta_rad"]),
        torque_impulse_mnms=1000
        * math.fsum(
            (s["end_s"] - r["end_s"]) * (r["torque_nm"] + s["torque_nm"]) / 2
            for r, s in pairwise(tail)
        ),
        bridge_net_return_mj=-counts["bridge_j"],
        chopper_mj=counts["discharge_j"],
        capacitor_delta_mj=counts["capacitor_j"],
        esr_mj=counts["esr_j"],
        source_mj=counts["source_j"],
        source_r_mj=counts["source_r_j"],
        dc_residual_mj=residual,
        last_above_1ma_ms=(
            1000 * (tail[last_high]["end_s"] - initial["end_s"]) if last_high is not None else None
        ),
    )


def case_report(root, angle, load, sub, compact):
    branches = {}
    reference = None
    common_config = None
    common_model = None
    for mode in ("powered", "release"):
        folder = root / f"{mode}-a{angle}-l{load}-s{sub}"
        meta = json.loads((folder / "startup.json").read_bytes())
        proto = (folder / "effective-protocol.json").read_bytes()
        case = json.loads(proto)
        release = mode == "release"
        if (
            hashlib.sha256(proto).hexdigest() != meta["protocol_sha256"]
            or meta["field_substeps"] != sub
            or meta.get("detect_tick") is not None
            or meta.get("off_tick") != (1880 if release else None)
            or case.pop("commanded_off_tick", None) != (1880 if release else None)
            or meta.get("gate_off_reason") != ("commanded" if release else None)
            or abs(meta["end_s"] - END) > TOL
            or abs(math.degrees(case["initial_theta_mechanical_rad"]) - angle) > 1e-8
            or case["load_schedule"][-1][1] != load
            or case["sample_period_s"] != 0.00005
            or case["impulse_enable_ms"] != 92
            or case["impulse_trim_limit_a"] != 0.0375
            or case["impulse_gain_a_per_nms"] != 65
        ):
            raise ValueError("unexpected settings or native provenance")
        model = tuple(meta[k] for k in ("table_sha256", "solver_sha256", "envelope_sha256"))
        if common_config is not None and (common_config != case or common_model != model):
            raise ValueError("powered/release protocols differ beyond gate command")
        common_config, common_model = case, model
        rows, edge = path_data(folder, release, compact)
        if reference is not None and rows[: edge + 1] != reference:
            raise ValueError("pre-release endpoint history differs")
        reference = rows[: edge + 1]
        branch = dict(metrics=metrics(rows, edge))
        if sub == 1:
            ids = envelope_indices(rows, edge)
            branch["wave"] = {
                k: [rows[i][v] * (1000 if k in ("ms", "torque_mnm") else 1) for i in ids]
                for k, v in WAVE.items()
            }
            branch["wave"]["bus_start_v"] = [rows[i]["bus_start_v"] for i in ids]
            branch["wave"]["dwell_start_ms"] = [
                1000 * (rows[i]["end_s"] - rows[i]["dwell_s"]) for i in ids
            ]
        branches[mode] = branch
    return dict(angle_deg=angle, load_nm=load, substeps=sub, branches=branches)


def study(root, compact=None):
    if compact is not None and compact.resolve() == root.resolve():
        raise ValueError("compact output must have its own directory")
    return dict(
        schema="oeal.gate-release.v1",
        cut_ms=94,
        end_ms=104,
        points=[case_report(root, a, load, 1, compact) for a, load in CASES],
        refinement=case_report(root, *CASES[1], 2, compact),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--compact", type=Path)
    args = p.parse_args()
    args.output.write_text(
        json.dumps(study(args.root, args.compact), separators=(",", ":"), allow_nan=False) + "\n"
    )
