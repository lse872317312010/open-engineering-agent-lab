"""Validate the age grid, including every sign interval and both archived map families."""

import argparse
import itertools
import json
from collections import Counter
from pathlib import Path

import numpy as np
from audit import near, real_blocks, sha
from enclosures import APERTURE_HASH, PARAMS, PLAN, enclose
from inputs import HERE, config, require, verified

SCALE = PARAMS["export_scale"]


def verdict(boxes):
    require(len(boxes) == 5 and boxes[-1] == [0] * 6, "missing structural zero")
    for box in boxes:
        require(len(box) == 6 and all(type(x) is int for x in box), "integer bounds")
        for i in (0, 2, 4):
            require(
                0 <= box[i + 1] - box[i] <= PLAN["accept"]["max_export_width_units"],
                "outward interval width",
            )
        require(box[4] >= 0, "negative magnitude")
    if any(b[4] > SCALE for b in boxes):
        return "outside"
    if all(b[5] < SCALE for b in boxes):
        return "inside"
    return "unresolved"


def confirmed(edge, key):
    expected = (*key[:3], list(key[3:]))
    require(
        tuple(edge[k] for k in ["hz", "scale", "gain", "grid_ns"]) == expected,
        "incorrect transition",
    )
    left, right = edge["age_ns"]
    require(
        type(left) is int
        and type(right) is int
        and right - left == PLAN["accept"]["transition_bracket_ns"],
        "age bracket",
    )
    require(key[3] <= left <= edge["candidate_ns"] <= right <= key[4], "unbounded candidate")
    boxes = [enclose(*key[:3], t) for t in (left, right)]
    require(boxes == edge["boxes"], "changed bracket roots")
    sides = [verdict(b) for b in boxes]
    require(sides == edge["verdicts"], "changed endpoint verdicts")
    require(edge["confirmed"] == (set(sides) == {"inside", "outside"}), "unverified verdict")
    return edge["confirmed"]


def require_inputs(root):
    meta = json.loads((root / "manifest.json").read_bytes())
    require(
        meta["schema"] == PLAN["schema"] and meta["evidence_level"] == PLAN["evidence_level"],
        "wrong scope",
    )
    require(meta["contract"] == APERTURE_HASH, "aperture plan")
    require(set(meta["files"]) == {"ages.json", "changes.json", "maps.npz"}, "missing evidence")
    for name, h in meta["files"].items():
        require(sha((root / name).read_bytes()) == h, "digest: " + name)
    for name, h in PLAN["anchors"].items():
        verified((HERE / "evidence" / name).read_bytes(), h, name)
    rows = json.loads((root / "ages.json").read_bytes())
    edges = json.loads((root / "changes.json").read_bytes())
    with np.load(root / "maps.npz", allow_pickle=False) as a:
        direct = a["direct"]
        ref = a["ref"]
    return rows, edges, direct, ref


def score(root):
    grid = PLAN["grid"]
    limits = PLAN["accept"]
    rows, edges, direct, ref = require_inputs(root)
    names = ("hz", "scale", "gain", "age_ns")
    axes = ("electrical_hz", "inductance_scale", "paper_gain", "age_ns")
    registered = list(itertools.product(*(grid[x] for x in axes)))
    n = len(registered)
    require(
        len(rows) == n and direct.shape == (n, 10, 10) and ref.shape == (n, 5, 5), "map cardinality"
    )
    require(np.all(np.isfinite(direct)) and np.all(np.isfinite(ref)), "nonfinite map")
    err = np.max(abs(direct - real_blocks(ref)), axis=(1, 2))
    require(err.max() <= limits["jacobian_abs"], "incorrect real map")
    parent = json.loads((HERE / "evidence/poles.json").read_bytes())
    anchors = {(r["hz"], r["scale"], r["gain"]): r for r in parent if r["edge_factor"] is None}
    prev = config()["clocks"]
    subset = list(itertools.product(*(prev[x] for x in axes[:3])))
    with np.load(HERE / "evidence/matrices.npz", allow_pickle=False) as z:
        previous = dict(zip(subset, z["reference"], strict=True))
    jumps = []
    maxima = Counter()
    for j, (r, key) in enumerate(zip(rows, registered, strict=True)):
        require(tuple(r[k] for k in names) == key, "out-of-order grid")
        expected = enclose(*key)
        require(r["boxes"] == expected, "Acb enclosure drift")
        vote = verdict(expected)
        require(vote == r["verdict"], "vote changed")
        near(r["errors"]["jacobian_abs"], err[j], 1e-13, "Jacobian drift")
        age = key[3]
        old = key[:3]
        fields = {"jacobian_abs", "matched_root_abs", "radius_abs", "det_scaled"}
        if age == 0:
            a = anchors[old]
            require(vote == a["classification"], "current sample disagreement")
            radius = sum(expected[0][4:]) / (2 * SCALE)
            require(abs(radius - a["rho_expm"]) <= limits["radius_abs"], "incorrect parent radius")
            fields.add("parent_rho_abs")
            near(ref[j, 0], ref[j, 4], limits["parent_map_abs"], "current sample not equal to i")
        elif {rows[j - 1]["verdict"], vote} == {"inside", "outside"}:
            jumps.append((*old, rows[j - 1]["age_ns"], age))
        if age in (0, 25000) and old in previous:
            fields.add("parent_map_abs")
            if age == 0:
                selected = ref[j, :4, :4].copy()
                selected[:, 0] += ref[j, :4, 4]
                target = previous[old][0, :4, :4]
            else:
                selected = ref[j]
                target = previous[old][2]
            near(selected, target, limits["parent_map_abs"], "clock anchor drift")
        require(set(r["errors"]) == fields, "wrong checks")
        for field, val in r["errors"].items():
            threshold = limits["radius_abs" if field == "parent_rho_abs" else field]
            require(0 <= val <= threshold, "failed gate: " + field)
            maxima[field] = max(maxima[field], val)
    boxes = np.array([r["boxes"] for r in rows], dtype=np.int64)
    centers = (boxes[:, :, 0] + boxes[:, :, 1] + 1j * (boxes[:, :, 2] + boxes[:, :, 3])) / (
        2 * SCALE
    )
    direct_roots = np.linalg.eigvals(direct)
    ref_roots = np.linalg.eigvals(ref)
    real_set = np.concatenate([centers, centers.conjugate()], axis=1)
    root_gap = 0.0
    for candidate, expected in ((direct_roots, real_set), (ref_roots, centers)):
        costs = abs(candidate[:, :, None] - expected[:, None, :])
        root_gap = max(root_gap, float(np.max(costs.min(axis=1))), float(np.max(costs.min(axis=2))))
        near(
            abs(candidate).max(axis=1),
            abs(expected).max(axis=1),
            limits["radius_abs"],
            "spectral radius",
        )
    require(root_gap <= limits["matched_root_abs"], "unmatched root")
    # The stored root multiplicities enter every complex determinant, including the double zero.
    det_gap = 0.0
    for p in config()["spectra"]["determinant_probes_re_im"]:
        z = complex(*p)
        for actual, expected in ((direct, real_set), (ref, centers)):
            reference = np.prod(z - expected, axis=1)
            det = np.linalg.det(z * np.eye(actual.shape[1]) - actual)
            det_gap = max(
                det_gap, float(np.max(abs(det - reference) / np.maximum(1, abs(reference))))
            )
    require(det_gap <= limits["det_scaled"], "off-axis determinant disagreement")
    done = sum(confirmed(edge, expected) for edge, expected in zip(edges, jumps, strict=True))
    return dict(
        total=n,
        classes=dict(Counter(r["verdict"] for r in rows)),
        paper_classes=dict(Counter(r["verdict"] for r in rows if r["gain"] == 0.4)),
        parent_maps=sum("parent_map_abs" in r["errors"] for r in rows),
        outward_cells=sum(len(r["boxes"]) for r in rows),
        transitions=len(jumps),
        confirmed=done,
        unresolved_edges=len(jumps) - done,
        maximum=dict(maxima),
        max_rescored_root_gap=root_gap,
        max_rescored_det_gap=det_gap,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("evidence", type=Path)
    p.add_argument("--report", type=Path)
    args = p.parse_args()
    text = json.dumps(score(args.evidence), indent=2, allow_nan=False)
    print(text)
    if args.report:
        args.report.write_text(text + "\n", encoding="utf-8")
