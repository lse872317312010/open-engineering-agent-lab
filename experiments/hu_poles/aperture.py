"""Post-startup, constant-age, on-time hold experiment on the registered grid."""

import argparse
import itertools
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
from enclosures import APERTURE_HASH, PARAMS, PLAN, classify, enclose
from inputs import HERE, Sources, config, read_inputs, verified
from schedule import sampled_step
from scipy.linalg import eigvals
from scipy.optimize import brentq, linear_sum_assignment
from study import digest, write_json


def cases():
    grid = PLAN["grid"]
    return itertools.product(grid["electrical_hz"], grid["inductance_scale"], grid["paper_gain"])


def measured(src, loop, scale, age):
    """Reuse both original holds, and the same plant on the shorter second subinterval."""
    remaining = 25000 - age
    if 0 < age < 25000:
        short = replace(loop.nominal, ts=2 * remaining * 1e-9)
        partial = src.producer.Loop(src.hu, src.base, short, scale, "hu_dual", 1000)

    def step(delta):
        at = sampled_step(loop, delta, True, False)
        if age == 0:
            at[-1] = at[0]
        elif remaining > 0:
            _, m, x, _, y = delta
            word, _, _, _ = loop.command(y, m, x, 0j)
            at[-1] = partial.hold(at[-1], word, loop.actual.h)[0]
        return at

    jac = np.empty((10, 10))
    for col in range(10):
        delta = np.zeros(5, dtype=complex)
        delta.view(float)[col] = 1e-4
        jac[:, col] = ((step(delta) - step(-delta)) / 2e-4).view(float)
    return jac


def reference(src, ref, hz, scale, age):
    # The independent augmented-state exponential evolves a stationary-frame hold.
    v = src.verifier
    i, _, _, w, y = np.eye(5, dtype=complex)
    selected = np.eye(5, dtype=complex)[:4].copy()
    selected[0] = y
    half = ref.g * i + ref.b * w
    command = ref.v1 @ selected
    end = ref.g * half + ref.b * command
    span = 2 * (25000 - age) * 1e-9
    f, b, _ = v.plant(dict(ref.cfg, period_s=span), hz, scale)
    return np.array([end, ref.next_mem @ selected, -y, ref.v2 @ selected, f * half + b * command])


def centers(boxes):
    return np.array([complex(b[0] + b[1], b[2] + b[3]) for b in boxes]) / (
        2 * PARAMS["export_scale"]
    )


def comparisons(src, direct, ref, boxes):
    approx = centers(boxes)
    all_roots = np.concatenate((approx, approx.conjugate()))
    direct_eig = eigvals(direct)
    ref_eig = eigvals(ref)
    costs = abs(direct_eig[:, None] - all_roots)
    match = linear_sum_assignment(costs)
    cost2 = abs(ref_eig[:, None] - approx)
    match2 = linear_sum_assignment(cost2)
    det_error = 0.0
    for xy in src.cfg["spectra"]["determinant_probes_re_im"]:
        z = complex(*xy)
        expect = np.prod(z - all_roots)
        test = np.linalg.det(z * np.eye(10) - direct)
        det_error = max(det_error, abs(expect - test) / max(1, abs(expect)))
    radius = max(abs(approx))
    return dict(
        jacobian_abs=float(np.max(abs(direct - src.verifier.real_blocks(ref)))),
        matched_root_abs=float(max(costs[match].max(), cost2[match2].max())),
        radius_abs=float(max(abs(radius - max(abs(direct_eig))), abs(radius - max(abs(ref_eig))))),
        det_scaled=float(det_error),
    )


def bracket(src, ref, hz, scale, gain, left, right):
    def residual(age):
        return float(max(abs(eigvals(reference(src, ref, hz, scale, age)))) - 1)

    root = brentq(residual, left, right, xtol=1e-7)
    lo = math.floor(root)
    coords = [lo, lo + 1]
    boxes = [enclose(hz, scale, gain, x) for x in coords]
    statuses = [classify(cells) for cells in boxes]
    return dict(
        hz=hz,
        scale=scale,
        gain=gain,
        grid_ns=[left, right],
        candidate_ns=root,
        age_ns=coords,
        verdicts=statuses,
        boxes=boxes,
        confirmed=set(statuses) == {"inside", "outside"},
    )


def verify_parent():
    for name, digest_value in PLAN["anchors"].items():
        verified((HERE / "evidence" / name).read_bytes(), digest_value, name)


def study(out, members):
    verify_parent()
    cfg = config()
    src = Sources(cfg, read_inputs(cfg, members))
    out.mkdir(parents=True, exist_ok=False)
    static = json.loads((HERE / "evidence/poles.json").read_bytes())
    original = {(r["hz"], r["scale"], r["gain"]): r for r in static if r["edge_factor"] is None}
    subset = cfg["clocks"]
    pairs = list(
        itertools.product(subset["electrical_hz"], subset["inductance_scale"], subset["paper_gain"])
    )
    with np.load(HERE / "evidence/matrices.npz", allow_pickle=False) as a:
        parent = dict(zip(pairs, a["reference"], strict=True))
    rows, edges, measured_rows, ref_rows = [], [], [], []
    for key in cases():
        hz, scale, gain = key
        loop, ref = src.loop(hz, scale, gain)
        prev = None
        for age in PLAN["grid"]["age_ns"]:
            direct = measured(src, loop, scale, age)
            independent = reference(src, ref, hz, scale, age)
            boxes = enclose(hz, scale, gain, age)
            decision = classify(boxes)
            errors = comparisons(src, direct, independent, boxes)
            if age == 0:
                errors["parent_rho_abs"] = abs(original[key]["rho_expm"] - max(abs(centers(boxes))))
            if age in (0, 25000) and key in parent:
                # At age zero the extra state copies i at the endpoint, and
                # the augmented map uses this copy for the next measurement.
                # Restrict to y=i before comparing the physical four-state map.
                f = independent.copy()
                if age == 0:
                    f[:, 0] += f[:, 4]
                    errors["parent_map_abs"] = float(
                        np.max(abs(f[:4, :4] - parent[key][0, :4, :4]))
                    )
                else:
                    errors["parent_map_abs"] = float(np.max(abs(f - parent[key][2])))
            row = dict(
                hz=hz,
                scale=scale,
                gain=gain,
                age_ns=age,
                boxes=boxes,
                verdict=decision,
                errors=errors,
            )
            if prev is not None and {prev["verdict"], decision} == {"inside", "outside"}:
                edges.append(bracket(src, ref, hz, scale, gain, prev["age_ns"], age))
            prev = row
            rows.append(row)
            measured_rows.append(direct)
            ref_rows.append(independent)
        if len(rows) % 1092 == 0:
            print(f"{len(rows)} positions recorded, {len(edges)} sign intervals", flush=True)
    write_json(out / "ages.json", rows)
    write_json(out / "changes.json", edges)
    np.savez_compressed(out / "maps.npz", direct=measured_rows, ref=ref_rows)
    manifest = dict(
        schema=PLAN["schema"],
        evidence_level=PLAN["evidence_level"],
        contract=APERTURE_HASH,
        files={name: digest(out / name) for name in ("ages.json", "changes.json", "maps.npz")},
    )
    write_json(out / "manifest.json", manifest)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--members", type=Path)
    args = p.parse_args()
    study(args.output, args.members)
