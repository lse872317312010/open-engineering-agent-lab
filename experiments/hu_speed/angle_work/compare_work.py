"""Compare historical field logs and bound first-pitch mechanical work without retuning."""

import argparse
import gzip
import hashlib
import io
import itertools
import json
import math
import re
import tarfile
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.interpolate import CubicSpline

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / "contract.json").read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def derivative(energy):
    """Negative angular energy derivative in N m, with a half-degree spacing."""
    h = math.radians(0.5)
    return (-energy[:-4] + 8 * energy[1:-3] - 8 * energy[3:-1] + energy[4:]) / (12 * h)


def load_scan(source, plant):
    with tarfile.open(source) as bundle:

        def read(name):
            return bundle.extractfile("evidence/no-load/" + name).read().decode()

        meta = json.loads(read("scan.json"))
        geo = meta["geometry"]
        require(
            meta["solver_sha256"] == plant["xfemm_sha256"]
            and [geo[k] for k in ("slots", "poles", "period_deg", "length_mm", "origin_deg")]
            == [12, 8, 15, 50, 22.5],
            "motor or angle reference differs",
        )
        series = {}
        for mode, nodes in zip(("original", "refined"), SPEC["mesh_nodes"][1:], strict=True):
            rows = []
            for theta in np.arange(31) / 2:
                stem = f"{mode}/{theta:.9f}/"
                query = read(stem + "query.lua")
                angle = re.findall(r'mi_modifyboundprop\("bc_ag2",10,([^)]+)\)', query)
                require(len(angle) == 1 and float(angle[0]) == 22.5 + theta, "aperture")
                records = [
                    v
                    for v in read(stem + "last-solver.log").splitlines()
                    if v.startswith("NOLOAD ")
                ]
                require(len(records) == 1, "expected one solver line")
                a, b, c, stress, gap, u, band, depth, n = map(float, records[0].split()[1:])
                require(a == b == c == 0 and depth == 1 and nodes == n, "current, stack or nodes")
                rows.append([stress * 0.05, gap * 0.05, (u + band) * 0.05])
            stress, gap, energy = np.asarray(rows).T
            series[mode] = dict(stress=stress, gap=gap, work=derivative(energy))
        return series


def build_map(plant):
    pts = plant["points"]
    expected = itertools.product(range(91), [-0.6, 0, 0.6], [-1.5, 0, 1.5])
    require(
        plant["model_sha256"] == SPEC["model_sha256"]
        and [(p["angle_deg"], p["id_a"], p["iq_a"]) for p in pts] == list(expected),
        "grid identity",
    )
    tau = np.array([p["values"][3] for p in pts]).reshape(91, 3, 3)
    require(np.max(np.abs(tau[0] - tau[-1])) <= 0.008, "map seam torque")
    tau[0] = tau[-1] = (tau[0] + tau[-1]) / 2
    return CubicSpline(np.arange(91), tau, bc_type="periodic")


def mesh_check(table, scan):
    theta = np.arange(31) / 2
    samples = table(theta[None, :] + np.arange(6)[:, None] * 15)[:, :, 1, 1]
    baseline = samples[0]

    def rms(x):
        return float(np.sqrt(np.mean(x**2)))

    checks = dict(
        sector=max(rms(y - baseline) for y in samples[1:]),
        mesh_gap=rms(scan["original"]["gap"] - scan["refined"]["gap"]),
    )
    for name, s in scan.items():
        checks[name + "_map"] = rms(baseline - s["gap"])
        checks[name + "_stress"] = rms(s["stress"] - s["gap"])
        checks[name + "_energy"] = rms(s["work"] - s["gap"][2:-2])
    return dict(
        rms_nm=checks,
        consistent=all(v <= SPEC["rms_limit_nm"] for v in checks.values()),
        theta_deg=theta.tolist(),
        map_nm=baseline.tolist(),
        scan_nm={key: {m: x.tolist() for m, x in v.items()} for key, v in scan.items()},
    )


def angle_grid(start, direction, resolution):
    # The angular interpolator changes polynomial at integer mechanical degrees.
    x = np.arange(15 * resolution + 1) / resolution
    knots = direction * (np.arange(math.floor(start) - 16, math.ceil(start) + 17) - start)
    return np.unique(np.round(np.r_[x, knots[(knots > 0) & (knots < 15)]], 11))


def budgets(table, x, start, direction, load, initial, q_limit, phase_cap):
    theta = start + direction * x
    delta = np.diff(theta)
    # Bilinear current interpolation is a convex combination of rectangle corners.
    # KCL and amplitude-invariant Clarke give |dq|^2=2/3 sum(i_phase^2)<=4P^2/3.
    fraction = min(1, 2 * phase_cap / math.sqrt(3) / 1.5)

    def corners(values):
        res = values.copy()
        res[:, :, [0, 2]] = fraction * values[:, :, [0, 2]] + (1 - fraction) * values[:, :, [1]]
        return direction * res

    y = corners(table(theta))
    slope = corners(table(theta, 1))
    # Each cubic in an interval lies in the convex hull of its four Bernstein controls.
    offset = delta[:, None, None] / 3
    controls = np.stack([y[:-1], y[:-1] + offset * slope[:-1], y[1:] - offset * slope[1:], y[1:]])
    best = np.max(controls, axis=(0, 2, 3)) - direction * load

    def nominal(at):
        values = table(at)[:, 1, :]
        q = values[:, 2 if direction > 0 else 0]
        return direction * (values[:, 1] + q_limit / 1.5 * (q - values[:, 1]) - load)

    ends = nominal(theta)
    avg = (ends[:-1] + 4 * nominal((theta[:-1] + theta[1:]) / 2) + ends[1:]) / 6

    def integrate(t):
        return np.r_[initial, initial + np.cumsum(t * np.deg2rad(np.diff(x)))]

    return integrate(avg), integrate(best)


def actual(z, setup, table, inertia, direction):
    start = setup["angle_deg"]
    a = np.r_[math.radians(start), z["edge_theta_rad"]]
    w = np.r_[setup["initial_rad_s"], z["edge_speed_rad_s"]]
    travel = direction * np.rad2deg(a - a[0])
    stop = np.flatnonzero((direction * w <= 0) | (travel >= 15))
    k = int(stop[0]) if len(stop) else len(w) - 1
    event = ("pitch" if travel[k] >= 15 else "reversal") if len(stop) else "time_limit"
    tau = np.r_[table(start)[1, 1], z["edge_torque_nm"]]
    net = tau - setup["load_nm"] - 1e-5 * w
    work = np.cumsum(0.5 * (net[:k] + net[1 : k + 1]) * np.diff(a[: k + 1]))
    kinetic = inertia * w[: k + 1] ** 2 / 2
    residual = float(np.max(np.abs(kinetic[1:] - kinetic[0] - work)))
    require(residual <= 1e-7, "angle work vs measured kinetic energy")
    indices = np.unique(np.linspace(0, k, 61, dtype=int))
    require(np.all(np.diff(travel[indices]) > 0), "trajectory samples out of order")
    return dict(
        sampled_travel_deg=travel[indices].tolist(),
        sampled_energy_j=kinetic[indices].tolist(),
        event=event,
        travel_deg=float(travel[k]),
        time_s=float(z["edge_end_s"][k - 1]),
        residual_j=residual,
        peak_phase_a=float(max(np.max(np.abs(z["edge_i" + p + "_a"][:k])) for p in "abc")),
    )


def study(replay, scan):
    for source, key in [(replay, "replay_sha256"), (scan, "scan_sha256")]:
        require(
            hashlib.sha256(source.read_bytes()).hexdigest() == SPEC[key], "file identity: " + key
        )
    with ZipFile(replay) as kit:
        setup = json.loads(kit.read("experiments/hu_speed/contract.json"))
        motion = json.loads(kit.read("experiments/hu_motion/contract.json"))
        core = json.loads(kit.read("benchmarks/hu_field/contract.json"))
        require(
            core["reference_limit_a"] == 0.88 and motion["phase_peak_review_a"] == 0.95,
            "drive current limits",
        )
        plant = json.loads(gzip.decompress(kit.read("plant.json.gz")))
        table = build_map(plant)
        meshes = mesh_check(table, load_scan(scan, plant))
        rows = {}
        for name, s in setup["fixtures"].items():
            sign = math.copysign(1, s["increment_rad_s"])
            j = setup["J_kg_m2"]
            start = s["angle_deg"]
            energy = j * s["initial_rad_s"] ** 2 / 2
            with np.load(
                io.BytesIO(kit.read(f"expected/{name}-speed-codes-n2.npz")), allow_pickle=False
            ) as z:
                measured = actual(z, s, table, j, sign)
            levels = []
            for n in SPEC["intervals_per_degree"]:
                x = angle_grid(start, sign, n)
                nominal, upper = budgets(
                    table,
                    x,
                    start,
                    sign,
                    s["load_nm"],
                    energy,
                    core["reference_limit_a"],
                    motion["phase_peak_review_a"],
                )
                require(np.all(upper >= nominal - 1e-12), "relaxation must dominate reference")
                levels.append(
                    dict(
                        per_deg=n,
                        min_upper_j=float(min(upper)),
                        distance_deg=float(x[np.argmin(upper)]),
                        min_reference_j=float(min(nominal)),
                    )
                )
            travel = np.arange(61) / 4
            excluded = all(r["min_upper_j"] < SPEC["threshold_j"] for r in levels)
            rows[name] = dict(
                initial_j=energy,
                levels=levels,
                excluded=excluded,
                record=measured,
                travel_deg=travel.tolist(),
                nominal_j=np.interp(travel, x, nominal).tolist(),
                upper_j=np.interp(travel, x, upper).tolist(),
            )
        return dict(schema=SPEC["schema"], mesh=meshes, fixtures=rows)


def compare(a, b):
    if isinstance(a, dict):
        require(a.keys() == b.keys(), "different keys")
        for k in a:
            compare(a[k], b[k])
    elif isinstance(a, list) and a and isinstance(a[0], dict):
        for x, y in zip(a, b, strict=True):
            compare(x, y)
    elif isinstance(a, (list, float)):
        np.testing.assert_allclose(a, b, atol=1e-11, rtol=1e-8)
    else:
        require(a == b, "different conclusions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("scan", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--check", type=Path)
    args = parser.parse_args()
    result = study(args.replay, args.scan)
    if args.check:
        compare(result, json.loads(args.check.read_bytes()))
    else:
        with args.output.open("x") as file:
            json.dump(result, file, allow_nan=False, indent=2)
            file.write("\n")
    print(result["mesh"]["rms_nm"])
    for name, r in result["fixtures"].items():
        print(name, r["excluded"], r["levels"], r["record"])
