"""Post hoc chart comparisons, 10.3390/ai6080173. No inference or data split assumed."""

import csv
import json
from hashlib import sha256
from itertools import pairwise, permutations, product
from math import isfinite, sqrt
from pathlib import Path
from statistics import fmean

from experiments.track_f.followup.sheng.check_figures import PAIR_HEADER, PROBE_HEADER
from experiments.track_f.followup.sheng.native_drive import run_native
from experiments.track_f.sheng.model import FEATURE_UNITS

HERE = Path(__file__).parent
UNITS = {
    "panel": "index", "segment": "index", "x12": "px", "axis12": "plot index",
    "measured12": "degC", "predicted12": "degC", "prediction_minus_measurement": "K",
    "abs12": "K", "abs12_low": "K", "abs12_high": "K",
    "x13": "px", "squared13_low": "K^2", "squared13_high": "K^2",
}


def _load(name, digest, header):
    data = (HERE / name).read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"{name} SHA-256 mismatch")
    reader = csv.reader(data.decode("ascii").splitlines())
    if next(reader) != header:
        raise ValueError("unexpected extracted columns")
    rows = [tuple(map(float, row)) for row in reader]
    if not rows or any(len(row) != len(header) or not all(map(isfinite, row)) for row in rows):
        raise ValueError("invalid digitized rows")
    return rows


def _save(path, header, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def scale(ticks):
    bottom, top, low, high = ticks
    if not bottom > top or not high > low:
        raise ValueError("inverted ticks")
    return (high - low) / (bottom - top)


def reading(y, ticks):
    return ticks[2] + (ticks[0] - y) * scale(ticks)


def _visible(c, pairs):
    for panel, x, green, blue, xr, top, bottom in pairs:
        p = int(panel)
        ts, te = (c[fig]["ticks_y"][p] for fig in ("fig12", "fig13"))
        a, b = c["fig12"]["ticks_x_0_60000"][p]
        segment = next(i for i, (u, v) in enumerate(pairwise(c["fig12"]["segments_x"][p]))
                       if u < x < v)
        measured, predicted = reading(green, ts), reading(blue, ts)
        d = predicted - measured
        shift = 2 * c["mark_shift_px"] * scale(ts)
        yield [p, segment, int(x), 60000 * (x - a) / (b - a), measured, predicted, d,
               abs(d), max(0, abs(d) - shift), abs(d) + shift, int(xr),
               max(0, reading(bottom, te)), max(0, reading(top, te))]


def ranking(c, anchors, variant):
    """Compare only common, visible green anchors. Equal weight per channel and segment."""
    ids = c["notebook_profile_ids"]
    s, t = c["fig12"]["ticks_y"], c["tnn"]["ticks_y"]
    errors = {(p, j): [] for p in range(4) for j in range(3)}
    seen = set()
    for v, panel, segment, pct, y, *refs in anchors:
        if v != variant:
            continue
        p, j = int(panel), int(segment)
        key = (p, j, pct)
        if key in seen or pct not in range(5, 100, 5) or len(refs) != 3:
            raise ValueError("invalid or duplicate anchor")
        seen.add(key)
        errors[p, j].append([abs(reading(y, s[p]) - reading(r, t[k][p]))
                             for k, r in enumerate(refs)])
    if not all(errors.values()):
        raise ValueError("missing shared support for a panel or segment")
    # All permutations use each notebook profile once, so the bound is common to all.
    sensitivity = c["mark_shift_px"] * fmean(
        scale(s[p]) + scale(t[j][p]) for p, j in errors
    )
    ranks = []
    for order in permutations(range(3)):
        score = fmean(fmean(e[order[j]] for e in group) for (_, j), group in errors.items())
        ranks.append((score, tuple(ids[k] for k in order)))
    return sorted(ranks), len(seen), sensitivity


def _orders(c, anchors, output):
    rows, best, margins = [], [], []
    for v, _ in enumerate(c["green_threshold_and_halfwidth_per_mille"]):
        ranks, count, shift = ranking(c, anchors, v)
        best.append(ranks[0][1])
        margins.append(ranks[1][0] - ranks[0][0] - 2 * shift)
        for score, ids in ranks:
            rows.append([v, *ids, count, score, shift])
    _save(output / "orders.csv", ["variant", "first", "second", "third", "anchors",
                                  "balanced_abs_degC", "max_mark_shift_degC"], rows)
    return {"common_anchors": rows[0][4], "best_order": list(best[0]),
            "best_balanced_abs_degC": rows[0][5], "runner_up_balanced_abs_degC": rows[1][5],
            "variants_with_same_winner": best.count(best[0]),
            "min_gap_after_mark_shift_degC": min(margins)}


def _spans(c, order, output):
    """Separate horizontal-scale comparison. No use of interval lengths in ranking."""
    a, b = c["fig12"]["ticks_x_0_60000"][0]
    left, right = c["tnn"]["segments_x"][0]
    rows = []
    for j, (x, y) in enumerate(pairwise(c["fig12"]["segments_x"][0])):
        for pid, (u, v, count) in zip(c["notebook_profile_ids"], c["tnn"]["pm_ticks_x"],
                                      strict=True):
            span = 60000 * (y - x) / (b - a)
            iters = count * (right - left) / (v - u)
            rows.append([j, pid, span, iters, abs(span - iters), int(pid == order[j])])
    _save(output / "spans.csv", ["segment", "profile_id", "axis12_span", "notebook_iters",
                                 "abs_index_gap", "green_match"], rows)
    return {"max_matched_index_gap": max(r[4] for r in rows if r[5]),
            "min_other_index_gap": min(r[4] for r in rows if not r[5])}


def _widths(c, output):
    f = c["fig5"]
    a, b = f["ticks_x_50_100"]
    rows = []
    for i, (left, right) in enumerate([f["red_x"], *f["blue_x"]]):
        x = (left + right) / 2
        estimates = [50 + 50 * (x + dx - a - da) / (b + db - a - da)
                     for dx, da, db in product((-1, 1), repeat=3)]
        rows.append([int(i == 0), x, 50 + 50 * (x - a) / (b - a),
                     min(estimates), max(estimates)])
    _save(output / "widths.csv", ["best_marker", "x_px", "width", "low", "high"], rows)
    return {"fig5_best_width": rows[0][2], "fig5_best_width_range": rows[0][3:],
            "fig5_clusters_below_range": sum(r[4] < f["hidden_dim_range_section_3_1"][0]
                                              for r in rows[1:])}


def _reports(c, old, output):
    # Preserve labels independently of the raster analysis. No model output is scored here.
    table = {"12": old["table3"], "14": c["table3_cnn_rnn"],
             "16": old["table3_without_sc_se"], "17": old["table3_without_enhanced_loss"]}
    rows, conflicts = [], {}
    for number, (mse, maximum) in c["figure_labels_mse_c2_then_max_c"].items():
        row = table[number]
        pairs = list(zip(mse, row["mse_c2"], maximum, row["max_abs_c"], strict=True))
        conflicts[number] = sum((a != b) + (x != y) for a, b, x, y in pairs)
        rows.extend([int(number), p, *pair] for p, pair in enumerate(pairs))
    _save(output / "labels.csv", ["figure", "panel", "figure_mse_c2", "table_mse_c2",
                                   "figure_max_c", "table_max_c"], rows)
    limits = c["fig13"]
    peaks = []
    for p, ys in enumerate(zip(*limits["top_y_by_threshold"], strict=True)):
        ticks = limits["ticks_y"][p]
        peaks.append([p, sqrt(reading(ys[1], ticks)), sqrt(reading(max(ys) + 2, ticks)),
                      sqrt(reading(min(ys) - 2, ticks)), old["fig12"]["max_abs_c"][p],
                      old["table3"]["max_abs_c"][p]])
    _save(output / "peaks.csv", ["panel", "peak13_c", "sensitivity_low_c", "sensitivity_high_c",
                                  "reported12_c", "reported_table_c"], peaks)
    f = c["figure_labels_mse_c2_then_max_c"]
    return {"label_disagreements_vs_table3": conflicts,
            "cnn_lower_max_than_fig12_panels": sum(a < b for a, b in zip(
                f["14"][1], f["12"][1], strict=True)),
            "fig13_visible_peaks_degC": [p[1] for p in peaks]}


def run(output: Path) -> dict:
    c = json.loads((HERE / "input.json").read_bytes())
    native = run_native(HERE.parents[3], output, c["native"])
    old = json.loads((HERE.parents[1] / "sheng/input.json").read_bytes())["reported_only"]
    h = c["extraction_sha256"]
    anchors = _load("anchors.csv", h["anchors.csv"], PROBE_HEADER)
    pairs = _load("pairs.csv", h["pairs.csv"], PAIR_HEADER)
    trace = list(_visible(c, pairs))
    _save(output / "trace.csv", UNITS, trace)
    metrics = _orders(c, anchors, output) | _reports(c, old, output)
    metrics.update(_spans(c, metrics["best_order"], output))
    metrics.update(_widths(c, output))
    metrics.update({
        "visible_pairs": len(trace),
        "pairs_by_segment": [sum(r[1] == i for r in trace) for i in range(3)],
        "pairs_by_panel": [sum(r[0] == i for r in trace) for i in range(4)],
        "fig9_unaccounted_inputs": c["fig9_loss_widths"][0] - len(c["fig15_columns"]),
        "fig9_hidden_minus_table1": c["fig9_loss_widths"][1] - c["table1_ploss_hidden_dim"],
    })
    metrics.update(native.pop("metrics"))
    native_checks = native.pop("checks")
    return {
        **native,
        "scope": "Post hoc comparison of plotted traces, candidate profile orders and labels. "
                 "Separate synthetic OEAL native drive, heat-window and Eq. (4) test. "
                 "No trained model, raw sample inference or confirmed split.",
        "time_semantics": "Figure 12 index coordinates only. Dashed lines start new segments. "
                          "No elapsed-time conversion or joining of profiles. Separately, "
                          "native.csv averages losses on 50 control intervals from time_s to "
                          "next_time_s. Temperature outputs are at next_time_s.",
        "units": UNITS,
        "checks": {
            **native_checks,
            "panel_and_feature_order": old["order"] == c["panels"] and
            c["fig15_columns"] == [*FEATURE_UNITS, *c["panels"]],
            "common_anchor_counts": metrics["common_anchors"] == 206 and len(anchors) == 618,
            "display_bounds": len(trace) == 145 and all(
                row[8] <= row[7] <= row[9] and 0 <= row[11] <= row[12] for row in trace),
            "independent_fig12_labels": c["figure_labels_mse_c2_then_max_c"]["12"] ==
            [old["fig12"]["mse_c2"], old["fig12"]["max_abs_c"]],
        },
        "metrics": metrics,
        "missing": ["Sheng profile IDs, original records, outlier removal and normalization",
                    "13-feature schema, optimized loss widths and complete network definitions",
                    "Checkpoints, initialization, split and run corresponding to each figure"],
    }
