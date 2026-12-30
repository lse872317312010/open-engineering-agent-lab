"""Original Wallscheid Fig5/7 red/blue vector best-fit and orange deviation audit."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

SHA = "4f4ac5ba2c9c5b22d7607039f34188729837f42bd90939309a33fd998c294006"
# left panel index, right panel index, left y/temp tick pair,
# orange zero and positive tick + value, reported bias/BF
CAL = {
    7: (
        ("SY", 1, 99, 98.992, 20, 76.21802, 40, 89.08997, 77.70398, 5, 0.56, 84.3),
        ("ST", 223, 322, 167.64099, 20, 135.802, 60, 156.58502, 147.013, 5, 0.79, 82.2),
        ("SW", 454, 562, 235.466, 20, 212.03302, 60, 219.29401, 201.47101, 10, 1.47, 81.3),
        ("PM", 693, 797, 303.12598, 20, 268.63599, 60, 284.31299, 274.24701, 5, 0.57, 83.9),
    ),
    8: (
        ("SY", 1, 118, 102.44299, 20, 73.729, 80, 85.18195, 70.43298, 10, -0.28, 93.2),
        ("ST", 259, 385, 165.36401, 20, 134.138, 100, 149.04498, 134.45197, 10, -0.25, 93.5),
        ("SW", 528, 663, 228.44098, 20, 196.11798, 120, 210.39703, 195.48999, 10, 0.07, 93.7),
        ("PM", 809, 920, 279.75098, 50, 259.51001, 100, 272.06299, 258.72498, 10, 0.78, 82.1),
    ),
}
RED = (0.931273341178894, 0.12483406066894531, 0.16125734150409698)
BLUE = (0.1746700257062912, 0.21329060196876526, 0.5843290090560913)
ORANGE = (0.9569390416145325, 0.4742198884487152, 0.16108949482440948)


def visible_grid(draws, box, color, grid, yref, tref, gain):
    lo = np.full(len(grid), np.inf)
    hi = np.full(len(grid), -np.inf)
    count = np.zeros(len(grid), int)
    segment_count = 0
    xgrid = box.x0 + grid * box.width
    for d in draws:
        rect = d["rect"]
        if d["color"] != color or not (
            box.x0 - 0.4 <= rect.x0 <= rect.x1 <= box.x1 + 0.4
            and box.y0 - 0.4 <= rect.y0 <= rect.y1 <= box.y1 + 0.4
        ):
            continue
        for item in d["items"]:
            if item[0] != "l":
                raise ValueError("unexpected colored vector primitive")
            a, b = item[1:3]
            if a.x > b.x:
                a, b = b, a
            # At a zero-width vertical stroke, no positive time support.
            if b.x - a.x < 1e-9:
                continue
            i, j = np.searchsorted(xgrid, [a.x, b.x])
            if j > i:
                y = a.y + (b.y - a.y) * (xgrid[i:j] - a.x) / (b.x - a.x)
                val = tref + (yref - y) * gain
                lo[i:j] = np.minimum(lo[i:j], val)
                hi[i:j] = np.maximum(hi[i:j], val)
                count[i:j] += 1
            segment_count += 1
    mask = count > 0
    if segment_count < 100 or not mask.any():
        raise ValueError("source vector support differs")
    return lo, hi, count, segment_count


def metrics(draws, spec, n):
    node, left, right, z, t, plus, tp, e0, ep, ev, bias, bf = spec
    grid = (np.arange(n) + 0.5) / n
    lb, rb = draws[left]["rect"], draws[right]["rect"]
    gain = (tp - t) / (z - plus)
    egain = ev / (e0 - ep)
    red = visible_grid(draws, lb, RED, grid, z, t, gain)
    blue = visible_grid(draws, lb, BLUE, grid, z, t, gain)
    orange = visible_grid(draws, rb, ORANGE, grid, e0, 0.0, egain)
    mask = (red[2] > 0) & (blue[2] > 0) & (orange[2] > 0)
    if not mask.any():
        raise ValueError("common visible support missing")
    rl, rh = red[0][mask], red[1][mask]
    bl, bh = blue[0][mask], blue[1][mask]
    ol, oh = orange[0][mask], orange[1][mask]
    y = (rl + rh) / 2
    estimate = (bl + bh) / 2
    err = y - estimate
    direct = (ol + oh) / 2
    # Source drawing coordinate quantum ~.165pt; allowance one step on each path.
    # It is a graphical tolerance, NOT sensor/author data uncertainty.
    eb = 0.165 * 2 * gain
    ob = 0.165 * egain
    lower = rl - bh - eb
    upper = rh - bl + eb
    direct_lower = ol - ob
    direct_upper = oh + ob
    variance = y - y.mean()
    l1 = 100 * (1 - np.mean(abs(err)) / np.mean(abs(variance)))
    l2 = 100 * (1 - np.linalg.norm(err) / np.linalg.norm(variance))
    orange_l2 = 100 * (1 - np.linalg.norm(direct) / np.linalg.norm(variance))

    def absbox(lo, hi):
        return np.where((lo <= 0) & (hi >= 0), 0.0, np.minimum(abs(lo), abs(hi))), np.maximum(
            abs(lo), abs(hi)
        )

    elo, ehi = absbox(lower, upper)
    measured_lo, measured_hi = rl - 0.165 * gain, rh + 0.165 * gain
    denlo, denhi = absbox(measured_lo - measured_hi.mean(), measured_hi - measured_lo.mean())

    def fit_bounds(norm):
        return [
            float(100 * (1 - norm(ehi) / norm(denlo))),
            float(100 * (1 - norm(elo) / norm(denhi))),
        ]

    bf1box = fit_bounds(lambda v: np.sum(v))
    bf2box = fit_bounds(lambda v: np.linalg.norm(v))
    return dict(
        node=node,
        display_columns=n,
        common_columns=int(mask.sum()),
        coverage=float(mask.mean()),
        source_bias_C=bias,
        source_BF_percent=bf,
        red_minus_blue_bias_C=float(err.mean()),
        red_minus_blue_bias_interval_C=[float(lower.mean()), float(upper.mean())],
        orange_bias_C=float(direct.mean()),
        orange_bias_interval_C=[float(direct_lower.mean()), float(direct_upper.mean())],
        direct_deviation_mae_C=float(np.mean(abs(err - direct))),
        redblue_orange_box_overlap_fraction=float(
            np.mean((lower <= direct_upper) & (upper >= direct_lower))
        ),
        reversed_redblue_orange_overlap_fraction=float(
            np.mean((-upper <= direct_upper) & (-lower >= direct_lower))
        ),
        redblue_BF_L1_percent=float(l1),
        redblue_BF_L2_percent=float(l2),
        redblue_BF_L1_graphical_box_percent=bf1box,
        redblue_BF_L2_graphical_box_percent=bf2box,
        source_BF_inside_L1_box=bool(bf1box[0] <= bf <= bf1box[1]),
        source_BF_inside_L2_box=bool(bf2box[0] <= bf <= bf2box[1]),
        orange_BF_L2_percent=float(orange_l2),
        measured_display_mean_C=float(y.mean()),
        estimated_display_mean_C=float(estimate.mean()),
        source_color_path_segments=[red[3], blue[3], orange[3]],
        multiple_path_columns=[int(np.count_nonzero(a[2][mask] > 1)) for a in (red, blue, orange)],
    )


def run(pdf):
    pdf = Path(pdf)
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong original PDF")
    import fitz

    rows = []
    with fitz.open(pdf) as doc:
        for p, specs in CAL.items():
            draws = doc[p].get_drawings()
            if len(draws) != (1530 if p == 7 else 1754):
                raise ValueError("source path inventory differs")
            for spec in specs:
                a = metrics(draws, spec, 4000)
                b = metrics(draws, spec, 1000)
                rows.append(
                    dict(
                        figure=5 if p == 7 else 7,
                        **a,
                        refinement_l2_difference_pp=abs(
                            a["redblue_BF_L2_percent"] - b["redblue_BF_L2_percent"]
                        ),
                        refinement_bias_difference_C=abs(
                            a["red_minus_blue_bias_C"] - b["red_minus_blue_bias_C"]
                        ),
                    )
                )
    return dict(
        source_sha256=SHA,
        doi="10.1109/TEC.2015.2473673",
        source="Fig5/7 original red blue and orange vector display, Eq23/24",
        rows=rows,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    Path(a.out).write_text(
        json.dumps(run(a.source_pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
