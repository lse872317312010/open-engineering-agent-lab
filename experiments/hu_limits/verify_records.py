"""Check the new drive against its parent and independent numerical probes."""

import argparse
import math
from pathlib import Path

import numpy as np
from audit_limits import audit_one
from envelope import MAG, POLES, P, bernstein, load_map, phase_q, torque_ceiling
from limits_config import CFG, FIX, PLAN, SPEC, check, read, stem

# isort: split
from audit_field import MapCheck


def check_parent(results, parent):
    for n in (1, 2):
        with (
            np.load(parent / f"reverse-speed-codes-n{n}.npz", allow_pickle=False) as old,
            np.load(results / f"reverse-pi-n{n}.npz", allow_pickle=False) as new,
        ):
            for key in old.files:
                check(np.array_equal(old[key], new[key]), "parent signal changed: " + key)
            print(f"Matched all {len(old.files)} parent channels at n={n}")


def mutations(results, sources):
    table = MapCheck(sources / "plant.json.gz", CFG)
    trial = ("unseen", "feedforward", 2)
    with np.load(results / (stem(trial) + ".npz"), allow_pickle=False) as trace:
        raw = dict(trace)
    audit_one(raw, trial, table)
    changes = {
        "reference_rad_s": 0.01,
        "feedforward_nm": 0.001,
        "seen_theta_rad": 0.001,
        "ref_q_a": 0.01,
        "sample_s": 25e-6,
        "adc_a": 1,
        "encoder": 1,
        "compare_b": 1,
        "u1a": 1,
        "edge_rails": 1,
        "edge_torque_nm": 0.002,
        "edge_vdc_v": 0.05,
        "edge_tw_c": 0.02,
        "edge_speed_rad_s": 0.03,
    }
    for key, error in changes.items():
        altered = {**raw, key: raw[key].copy()}
        altered[key][40] += error
        try:
            audit_one(altered, trial, table)
        except ValueError:
            continue
        raise AssertionError("accepted tampering in " + key)
    print("Rejected", len(changes), "changed measurement, actuation and physical channels")


def probe(sources):
    # Independent admissible currents from the balanced abc hexagon, including
    # its vertices and edges. No use of the d-strip inverse in constructing them.
    table = MapCheck(sources / "plant.json.gz", CFG)
    maps = load_map(sources)
    rng = np.random.default_rng(715)
    vertices = P * np.array(
        [[1, 0, -1], [1, -1, 0], [0, -1, 1], [-1, 0, 1], [-1, 1, 0], [0, 1, -1]]
    )
    k = np.arange(90 * 20)
    for grid in PLAN["resolutions"]:
        n = grid["per_degree"]
        # Compare rotating phase constraints and an alternative B-spline map.
        t = k / n * (n // 20)
        x = np.arange(90 * n + 1) / n
        d = np.linspace(-0.6, 0.6, grid["d_strips"] + 1)
        phi = table.zero + POLES * np.deg2rad((x[:-1] + x[1:]) / 2)
        pad = np.full_like(phi, MAG * POLES * math.radians(0.5 / n))
        coeff = bernstein(maps["torque"], x)
        top = {}
        for s in (-1, 1):
            q = phase_q(phi, pad, s, d)
            top[s] = torque_ceiling(coeff, d, q, s)
        checked = 0
        for j in range(6):
            r = rng.random((len(k), 1))
            abc = np.r_[
                vertices[j] + np.zeros_like(r),
                vertices[j] + r * (vertices[(j + 1) % 6] - vertices[j]),
                (vertices[j] + r * (vertices[(j + 1) % 6] - vertices[j])) * rng.random((len(k), 1)),
            ]
            angles = np.r_[t, t, t] + rng.random(len(abc)) * 0.04999
            ab = abc[:, 0] + 1j * (abc[:, 1] - abc[:, 2]) / np.sqrt(3)
            dq = ab * np.exp(-1j * (table.zero + POLES * np.deg2rad(angles)))
            good = abs(dq.real) <= 0.6
            angles, dq = angles[good], dq[good]
            values = table.spline(angles)[:, :, :, 3]
            i = (dq.real >= 0).astype(int)
            q_index = (dq.imag >= 0).astype(int)
            u, v = dq.real / 0.6 + 1 - i, dq.imag / 1.5 + 1 - q_index
            tau = sum(
                wa * wb * values[np.arange(len(dq)), i + a, q_index + b]
                for a, wa in enumerate([1 - u, u])
                for b, wb in enumerate([1 - v, v])
            )
            where = np.floor(n * angles).astype(int)
            for s in (-1, 1):
                check(
                    np.all(s * tau <= top[s][where] + 1e-11), "feasible sample exceeds torque bound"
                )
            checked += len(dq)
        print(f"Grid {n}/degree bounded {checked} independent abc probes in both directions")


def cross_check(results, sources):
    """Test sampled currents and dc-link slew against the proposed startup envelopes."""
    from envelope import evaluate

    maps = load_map(sources)
    for name in ("reverse", "offset"):
        setup = FIX[name]
        sign = np.sign(setup["initial_rad_s"])
        bands = evaluate(maps, setup, PLAN["resolutions"][-1])
        for policy in PLAN["policies"]:
            with np.load(results / f"{name}-{policy}-n2.npz", allow_pickle=False) as z:
                x = sign * (np.rad2deg(z["edge_theta_rad"]) - setup["angle_deg"])
                q = sign * z["edge_iq_a"]
                w = sign * z["edge_speed_rad_s"]
                stop = np.flatnonzero((x >= 15) | (w <= 0))
                end = int(stop[0]) if len(stop) else len(x)
                index = np.searchsorted(bands["x"], x[:end], side="right") - 1
                check(np.all(index >= 0), "wrong launch direction")
                limit = np.minimum(bands["cap"], bands["launch"])
                check(
                    np.all(q[:end] <= limit[index] + 1e-8),
                    "startup current outside inferred limits",
                )
                v = np.minimum(12 + 2 * P, 10.8 + P * z["edge_end_s"] / 80e-6)
                check(np.all(z["edge_vdc_v"] <= v + 1e-9), "dc capacitor voltage")
                bound = bands["bus"]
                guess = np.interp(x[:end], bands["x"], bound)
                check(np.all(0.5 * SPEC["J_kg_m2"] * w[:end] ** 2 <= guess + 1e-7), "work bound")
    print("Checked launch q current, capacitor voltage and energy against four raw records")


def compare_reports(a, b):
    for left, right in zip(a["cases"], b["cases"], strict=True):
        for key in ("trace", "joint_pass", "speed_pass", "phase_review_pass", "status", "event"):
            check(left.get(key) == right.get(key), "replay changed " + key + " in " + left["trace"])
        if left["status"] == "complete":
            for key, tol in (
                ("peak_phase_a", 0.008),
                ("speed_rms_rad_s", 0.02),
                ("speed_peak_rad_s", 0.02),
                ("ripple_late_a", 0.008),
            ):
                check(abs(left[key] - right[key]) <= tol, key + " changed")
    for sub in ("launch", "window"):
        for name, r in a[sub].items():
            check(b[sub][name]["excluded"] == r["excluded"], sub + " decision changed")
    for policy, rows in a["prefix"].items():
        for r, s in zip(rows, b["prefix"][policy], strict=True):
            check(r["ms"] == s["ms"] and r["excluded"] == s["excluded"], "prefix decision changed")
    print("Fresh decision and metric checks passed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("results", type=Path)
    cli.add_argument("--sources", type=Path, default=Path.cwd())
    cli.add_argument("--parent", type=Path)
    cli.add_argument("--expected", type=Path)
    args = cli.parse_args()
    if args.parent:
        check_parent(args.results, args.parent)
    mutations(args.results, args.sources)
    probe(args.sources)
    cross_check(args.results, args.sources)
    if args.expected:
        compare_reports(read(args.expected / "report.json"), read(args.results / "report.json"))
