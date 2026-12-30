"""Exact source Fig7 vector centerline diagnostic; no native rerun or source traces."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

DOI = "10.3390/en18236113"
PDF_SHA = "8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997"
PRIOR_SHA = "b83cbc3e9ba3e494a4c3a9a6cbdcc43e6c306954da1c44b88cfbbde329f14d8c"
RECEIPT_SHA = "fa1396f3f23f1bc0f62f0aad663d5608e289d7b2f49e1bb11470ad3a414fec57"
CODE_PIN = "706da729c72b24e6ecd04a131ec0d7b5d084379cb392ae8b6edc163730dd92c4"
# Manually inspected labeled axes, path identities and exact segment counts.
SPEED = (
    ("a", "simulation", "motor", 2, 1, ((65, 66), (68,), (70,))),
    ("b", "experiment_display", "motor", 88, 2, ((142,), (143,))),
    ("d", "simulation", "load", 242, 1, ((304,), (305,), (306,))),
    ("e", "experiment_display", "load", 324, 2, ((378,), (379,))),
)
TORQUE = (
    ("g", "simulation", "m_s", 478, 1, 454.8273, 25.3669, ((527,), (528,), (529,))),
    ("h", "experiment_display", "m_se", 547, 2, 457.2206, 23.9578, ((590,), (591,))),
    (
        "i_top",
        "simulation_zoom",
        "m_s",
        602,
        0.5,
        579.5021,
        99.2940,
        ((653, 654), (655, 656), (657,)),
    ),
    ("i_bottom", "experiment_zoom", "m_se", 658, 0.5, 569.7369, 51.1991, ((705, 706), (707,))),
)
COUNTS = dict(
    zip(
        (
            65,
            66,
            68,
            70,
            142,
            143,
            304,
            305,
            306,
            378,
            379,
            527,
            528,
            529,
            590,
            591,
            653,
            654,
            655,
            656,
            657,
            705,
            706,
            707,
        ),
        (
            106,
            1860,
            1998,
            1998,
            4001,
            4001,
            2000,
            2000,
            2000,
            4001,
            4001,
            2000,
            2000,
            2000,
            4001,
            4001,
            30,
            41,
            30,
            39,
            40,
            35,
            33,
            15,
        ),
        strict=True,
    )
)
MODES = ("single", "multi", "ideal")
COLORS = ((0.0, 1.0, 0.0), (0.0, 0.0, 0.0), (1.0, 0.0, 1.0))
GUARDS = (0.5, 1.5)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, digest, size):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
        raise ValueError("exact unlinked input required")
    raw = p.read_bytes()
    if sha(raw) != digest:
        raise ValueError("exact input digest differs")
    return raw


def prior(root):
    from benchmarks import wrobel_figure7 as old

    if sha(Path(old.__file__).read_bytes()) != CODE_PIN:
        raise ValueError("reviewed native benchmark changed")
    root = Path(root).absolute()
    if root.resolve() != root:
        raise ValueError("unlinked prior directory required")
    r = json.loads(exact(root / "result.json", PRIOR_SHA, 3976115))
    rec = json.loads(exact(root / "receipt.json", RECEIPT_SHA, 201))
    if rec != dict(source_pdf_sha256=PDF_SHA, result_sha256=PRIOR_SHA, bytes=3976115):
        raise ValueError("prior receipt differs")
    if r["doi"] != DOI or r["source_pdf_sha256"] != PDF_SHA or r["hardware_acceptance"]:
        raise ValueError("prior scope differs")
    results = []
    for q in r["runs"]:
        # Retain censored branches, never fabricate a terminal rise time.
        results.append(
            {k: q[k] for k in ("mode", "plant_integrator", "ticks", "rise_90_stay_until_load_s")}
        )
    return results


def paths_for(draw, indices, color, box, duration, zero, scale):
    pieces = []
    for i in indices:
        z = draw[i]
        a = z["items"]
        if (z["type"], z["color"], len(a), z["width"]) != ("s", color, COUNTS[i], 2.5):
            raise ValueError("trace path identity differs")
        if any(q[0] != "l" for q in a) or any(a[j][2] != a[j + 1][1] for j in range(len(a) - 1)):
            raise ValueError("discontinuous source path")
        v = np.array([tuple(a[0][1]), *(tuple(q[2]) for q in a)])
        # Small right-margin clipping excursions permitted only by explicit source tolerance.
        if (
            np.any(np.diff(v[:, 0]) < 0)
            or v[:, 0].min() < box.x0 - 0.05
            or v[:, 0].max() > box.x1 + 0.05
        ):
            raise ValueError("trace order or clipping differs")
        t = (v[:, 0] - box.x0) * duration / box.width
        y = (zero - v[:, 1]) / scale
        if not np.isfinite(t).all() or not np.isfinite(y).all():
            raise ValueError("invalid vector coordinates")
        pieces.append(np.column_stack([t, y]))
    return pieces


def subsegments(pieces, lo, hi):
    """Clip each primitive independently; do not interpolate across absent path gaps."""
    for a in pieces:
        for (x, y), (u, v) in zip(a[:-1], a[1:], strict=True):
            if u < lo or x > hi:
                continue
            if u == x:
                yield x, y, u, v
                continue
            left, h = max(x, lo), min(u, hi)
            yield left, y + (v - y) * (left - x) / (u - x), h, y + (v - y) * (h - x) / (u - x)


def last_outside(pieces, lo, hi, low, high=math.inf):
    """Last displayed outside-band time, right-censored if final display is outside."""
    if not low < high or not lo < hi:
        raise ValueError("invalid metric window/band")
    last = lo
    end = lo
    endpoint_inside = False
    for left, y, h, v in subsegments(pieces, lo, hi):
        if left > end + 1e-3 and end > lo:
            # The simulated motor single starts with a clipped below-zero gap;
            # it precedes the final 90% crossing and is not filled.
            last = max(last, left)
        end = h
        endpoint_inside = low <= v <= high
        if not endpoint_inside:
            last = h
        elif y < low or y > high:
            b = low if y < low else high
            last = max(last, left + (h - left) * (b - y) / (v - y))
    if end < hi - 1e-3 or not endpoint_inside:
        return None
    return float(last)


def guarded_metric(pieces, lo, hi, target, band, dy, dt, rise=False):
    if rise:
        base = last_outside(pieces, lo, hi, target)
        lower = last_outside(pieces, lo, hi, target - dy)
        upper = last_outside(pieces, lo, hi, target + dy)
    else:
        base = last_outside(pieces, lo, hi, target - band, target + band)
        lower = last_outside(pieces, lo, hi, target - band - dy, target + band + dy)
        upper = (
            last_outside(pieces, lo, hi, target - band + dy, target + band - dy)
            if band > dy
            else None
        )
    return dict(
        center_s=None if base is None else base - lo,
        interval_s=[
            None if lower is None else max(0.0, lower - lo - dt),
            None if upper is None else upper - lo + dt,
        ],
    )


def run(pdf, prior_root):
    import fitz

    raw = exact(pdf, PDF_SHA, 4145391)
    previous = prior(prior_root)
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 13:
            raise ValueError("source page count differs")
        draw = doc[10].get_drawings()
    if len(draw) != 827:
        raise ValueError("source drawing inventory differs")
    velocity = []
    for panel, kind, port, bi, duration, ids in SPEED:
        box = draw[bi]["rect"]
        if draw[bi]["fill"] != (1.0, 1.0, 1.0):
            raise ValueError("axis identity differs")
        for mode, ix, color in zip(MODES[: len(ids)], ids, COLORS[: len(ids)], strict=True):
            pieces = paths_for(draw, ix, color, box, duration, box.y1, box.height)
            event = duration / 2
            # Exact 90% stays to nominal load, as used by old native results.
            # Event .5s simulation visible red load step; 1s experimental disturbance
            # only a nominal chart interpretation, since no measured load clock.
            rows = []
            for w in GUARDS:
                dy, dt = w / box.height, w * duration / box.width
                rows.append(
                    dict(
                        width_pt=w,
                        rise90=guarded_metric(pieces, 0, event, 0.75 * 0.9, 0, dy, dt, True),
                        rise95=guarded_metric(pieces, 0, event, 0.75 * 0.95, 0, dy, dt, True),
                        recover5pct=guarded_metric(
                            pieces, event, duration - 1e-3, 0.75, 0.75 * 0.05, dy, dt
                        ),
                        recover2pct=guarded_metric(
                            pieces, event, duration - 1e-3, 0.75, 0.75 * 0.02, dy, dt
                        ),
                    )
                )
            v = [max(y, z) for _, y, _, z in subsegments(pieces, 0, event)]
            velocity.append(
                dict(
                    panel=panel,
                    scope=kind,
                    port=port,
                    mode=mode,
                    path_ids=list(ix),
                    segment_count=sum(COUNTS[i] for i in ix),
                    conditional_event_s=event,
                    startup_center_peak_pu=max(v),
                    startup_peak_intervals_pu=[
                        [max(v) - w / box.height, max(v) + w / box.height] for w in GUARDS
                    ],
                    guards=rows,
                )
            )
    torque = []
    for panel, kind, port, bi, duration, zero, scale, ids in TORQUE:
        box = draw[bi]["rect"]
        for mode, ix, color in zip(MODES[: len(ids)], ids, COLORS[: len(ids)], strict=True):
            pieces = paths_for(draw, ix, color, box, duration, zero, scale)
            peak = max(float(a[:, 1].max()) for a in pieces)
            torque.append(
                dict(
                    panel=panel,
                    scope=kind,
                    printed_port=port,
                    mode=mode,
                    path_ids=list(ix),
                    segment_count=sum(COUNTS[i] for i in ix),
                    center_positive_peak_pu=peak,
                    intervals_pu=[[peak - w / scale, peak + w / scale] for w in GUARDS],
                )
            )
    pair_deltas = []
    for panel in ("a", "b", "d", "e"):
        single = next(q for q in velocity if q["panel"] == panel and q["mode"] == "single")
        multi = next(q for q in velocity if q["panel"] == panel and q["mode"] == "multi")
        r = {}
        for key in ("rise90", "rise95", "recover5pct", "recover2pct"):
            a, b = single["guards"][1][key], multi["guards"][1][key]
            aa, bb = a["interval_s"], b["interval_s"]
            r[key] = dict(
                center_s=a["center_s"] - b["center_s"],
                interval_s=[
                    aa[0] - bb[1] if None not in (aa[0], bb[1]) else None,
                    aa[1] - bb[0] if None not in (aa[1], bb[0]) else None,
                ],
            )
        pair_deltas.append(dict(panel=panel, single_minus_multi=r))
    zoom_checks = []
    for full, zoom in (("g", "i_top"), ("h", "i_bottom")):
        for q in (t for t in torque if t["panel"] == full):
            z = next(t for t in torque if t["panel"] == zoom and t["mode"] == q["mode"])
            gap = abs(q["center_positive_peak_pu"] - z["center_positive_peak_pu"])
            if gap > 0.002:
                raise ValueError("same-source zoom peak disagreement")
            zoom_checks.append(dict(panel=full, zoom=zoom, mode=q["mode"], center_gap_pu=gap))
    # Existing native 90%-stays-before-load metric is comparable ONLY to simulated
    # chart motor/load display, not to experiment. Infeasible branches remain null.
    lookup = {(q["mode"], q["port"]): q for q in velocity if q["scope"] == "simulation"}
    comparisons = []
    for q in previous:
        mode = q["mode"]
        source_mode = "multi" if mode.startswith("multi") else mode
        values = []
        for port, v in zip(("motor", "load"), q["rise_90_stay_until_load_s"], strict=True):
            g = lookup[source_mode, port]["guards"][1]["rise90"]["interval_s"]
            values.append(
                dict(
                    port=port,
                    source_wide_interval_s=g,
                    native_s=v,
                    in_display=None if v is None or None in g else g[0] <= v <= g[1],
                )
            )
        comparisons.append(q | dict(comparisons=values))
    return dict(
        doi=DOI,
        pdf_sha256=PDF_SHA,
        prior_sha256=PRIOR_SHA,
        prior_receipt_sha256=RECEIPT_SHA,
        prior_code_sha256=CODE_PIN,
        runner_sha256=sha(Path(__file__).read_bytes()),
        source_page=11,
        source_vector_only=True,
        source_raw_data_available=False,
        source_original_rise_recovery_definition_known=False,
        experimental_load_epoch_known=False,
        author_hardware_reproduction=False,
        native_rerun=False,
        scientific_acceptance=False,
        velocity=velocity,
        torque=torque,
        source_pair_deltas=pair_deltas,
        same_source_zoom_checks=zoom_checks,
        prior_native_rise=comparisons,
    )


def encode(r):
    return (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--prior", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    raw = encode(run(a.pdf, a.prior))
    out = a.out.absolute()
    if a.verify_only:
        if exact(out, sha(raw), len(raw)) != raw:
            raise ValueError("reviewed result differs")
        return
    if out.exists() or out.is_symlink() or out.parent.resolve() != out.parent:
        raise ValueError("fresh private output required")
    with tempfile.NamedTemporaryFile(dir=out.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(raw)
    try:
        os.link(temp, out)
    finally:
        temp.unlink()


if __name__ == "__main__":
    main()
