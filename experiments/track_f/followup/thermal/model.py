"""DOI 10.1016/j.engappai.2022.105537. Structural evidence and a fixed-port probe."""

import csv
import hashlib
import json
from itertools import combinations, pairwise, product
from math import log10
from pathlib import Path

import numpy as np

from experiments.track_f.followup.thermal.alignment import (
    MEASURED,
    TORCH,
    demo_features,
    fit_scaler,
    native_alignment,
)
from experiments.track_f.thermal.model import DT, FOLDS, INTERNAL, step
from oeal.refined_thermal import NAMES

HERE = Path(__file__).parent
NODES = ("PM", "SY", "ST", "SW", "A", "C")
EDGES = tuple(combinations(range(6), 2))[:-1]  # omit A–C, which touches no state
ORDER = [f"{NODES[i]}-{NODES[j]}" for i, j in EDGES]
UNITS = {
    "time_s": "s",
    **{f"{key}_{NAMES[j]}": "1" for key in ("all", "pruned", "removed") for j in INTERNAL},
    "removed_linf": "1",
    "bound": "1",
    "port_error": "1",
    "balance_error": "1",
}


def _save(path, columns, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def counts(pi, gamma):
    """Kernel entries, affine biases, total including four log-capacities."""
    layers = [*pairwise(pi), *pairwise(gamma)]
    weights = sum(a * b for a, b in layers)
    biases = sum(b for _, b in layers)
    return weights, biases, weights + biases + 4


def compact(outputs, limit=128):
    """Exhaustive 64-parameter pairs for 1–3 affine layers and positive widths."""

    def feasible(out):
        for depth in range(3):
            for hidden in product(range(1, limit + 1), repeat=depth):
                shape = (9, *hidden, out)
                cost = sum((a + 1) * b for a, b in pairwise(shape))
                if cost < 60:
                    yield shape, cost

    return [(p, g) for (p, a), (g, b) in product(feasible(4), feasible(outputs)) if a + b == 60]


def _architectures(cfg, old, path):
    spec = old["table2_interpretation"]
    design = cfg["design"]
    pi, gamma = spec["loss_widths"], spec["conductance_widths"]
    rows = []

    def record(case, p, g):
        # Hidden widths zero-padded on the right. Outputs and inputs are literal.
        wp, wg = (*p[1:-1], 0, 0), (*g[1:-1], 0, 0)
        w, b, total = counts(p, g)
        directed = 12 if g[-1] == 9 else 20
        flops = 2 * w + 3 * directed + 12
        grid = int(all(n & (n - 1) == 0 for n in (*p[1:-1], *g[1:-1])))
        rows.append([case, *wp[:2], *wg[:2], g[-1], w, b, total, grid, flops])
        return total

    demo = record(0, design["demo_pi"], design["demo_gamma"])
    hpo = record(1, pi, gamma)
    active = record(1, pi, [*gamma[:-1], 14])
    minima = []
    for m in (9, 14, 15):
        minima.append(record(2, (9, 1, 4), (9, 1, m)))
        for p, g in compact(m, design["hidden_max"]):
            record(3, p, g)
    small = [r for r in rows if r[0] == 3]
    _save(
        path,
        [
            "case",
            "pi1",
            "pi2",
            "gamma1",
            "gamma2",
            "edges",
            "weights",
            "biases",
            "params",
            "powers_of_two",
            "arithmetic_ops",
        ],
        rows,
    )
    report = old["table3_reported_only"]
    return {
        "demo_parameters": demo,
        "hpo_15_parameters": hpo,
        "hpo_14_parameters": active,
        "hpo_gap": report["hpo"]["n_parameters"] - hpo,
        "hpo_15_arithmetic_ops": rows[1][-1],
        "minima_9_14_15": minima,
        "compact_counts_9_14_15": [sum(row[5] == n for row in small) for n in (9, 14, 15)],
        "compact_pruned_grid_candidates": sum(r[5] == 9 and r[9] == 1 for r in small),
        "compact_flops_match_count": sum(r[-1] == design["small_flops"] for r in small),
    }


def _center(start, weights):
    if min(weights) < 0 or sum(weights) == 0:
        raise ValueError("missing or negative raster mass")
    return sum((start + i) * w for i, w in enumerate(weights)) / sum(weights)


def _axis(ticks, values):
    centers = [_center(start, weights) for start, weights in ticks]
    x, y = sum(values) / len(values), sum(centers) / len(centers)
    slope = sum((a - x) * (b - y) for a, b in zip(values, centers, strict=True)) / sum(
        (a - x) ** 2 for a in values
    )
    return slope, y - slope * x


def _plot(figure, path):
    ax, bx = _axis(figure["x_tick_ink"], [2, 3, 4])
    ay, by = _axis(figure["y_tick_ink"], [2, 4, 6, 8, 10])
    columns = []
    for x0, green, blue in figure["columns_green_blue"]:
        pruned = sum(green) > sum(blue)
        x = _center(x0, green if pruned else blue)
        size = 10 ** ((x - bx) / ax)
        columns.append([x0, sum(green), sum(blue), int(pruned), x, size, round(size)])
    _save(
        path,
        ["x0_px", "green_excess", "blue_excess", "pruned", "center_px", "size", "nearest_integer"],
        columns,
    )
    n, sx, sy = figure["red_count_sumx_sumy"]
    return {
        "digitized_sizes": [r[-1] for r in columns],
        "digitized_pruned": [r[3] for r in columns],
        "max_column_rounding_gap": max(abs(r[-1] - r[-2]) for r in columns),
        "hpo_center_size": 10 ** ((sx / n - bx) / ax),
        "hpo_center_mse_k2": (sy / n - by) / ay,
        "hpo_gap_1511_px": sx / n - (ax * log10(1511) + bx),
        "hpo_gap_1525_px": sx / n - (ax * log10(1525) + bx),
    }


def expand_conductances(edges):
    """Map named active head outputs to the order expected by the Track F cell.

    Insert zeros after activation. A zero preactivation need not give zero conductance.
    """
    if not edges or not set(edges) <= set(ORDER):
        raise ValueError("expected named active edges in canonical orientation")
    gamma = np.array([edges.get(name, 0) for name in [*ORDER, "A-C"]])
    if gamma.shape != (15,) or gamma.dtype.kind not in "iuf" or not np.isfinite(gamma).all():
        raise ValueError("each conductance must be a finite real scalar")
    if np.any(gamma < 0):
        raise ValueError("negative conductance")
    return gamma


def _probe(t, edges):
    """Compare edge incidence to the existing Eq. (8) cell as a linear operator."""
    exchange = np.zeros(6)
    gamma = expand_conductances(edges)
    for key, g in edges.items():
        i, j = (NODES.index(s) for s in key.split("-"))
        flow = g * (t[j] - t[i])
        exchange[i] += flow
        exchange[j] -= flow
    # Unit multiplier, no forcing. This probes only the exchange term. No
    # capacity, temperature prediction or power-loss estimate is inferred.
    q = (step(t[:4], t[4:], np.zeros(4), np.zeros(4), gamma) - t[:4]) / DT
    return exchange[:4], max(abs(q - exchange[:4])), abs(exchange.sum())


def _trace(cfg, temperatures, path=None):
    obs = cfg["observations"]
    if obs["order"] != ORDER or set(obs["medians"]) != set(ORDER):
        raise ValueError("edge names or order differ from the author's saved output")
    gamma = obs["medians"]
    remove = cfg["figure11_dashed"]
    if obs["optional_drop_masks"] != [[*remove, "A-C"]] * 2:
        raise ValueError("mask differs from the historical optional drop lists")
    kept = {k: v for k, v in gamma.items() if k not in remove}
    incident = np.zeros(6)
    for key in remove:
        for node in key.split("-"):
            incident[NODES.index(node)] += gamma[key]
    source = cfg["exchange"]
    if source["period_s"] != DT or source["temperature_scale_c"] != 200:
        raise ValueError("unexpected measurement scale or sample time")
    rows = []
    for tick, sample in enumerate(temperatures):
        t = np.asarray(sample, dtype=float) / source["temperature_scale_c"]
        full, e1, b1 = _probe(t, gamma)
        pruned, e2, b2 = _probe(t, kept)
        removed = full - pruned
        bound = np.ptp(t) * max(incident[:4])
        rows.append(
            [
                tick * DT,
                *full,
                *pruned,
                *removed,
                max(abs(removed)),
                bound,
                max(e1, e2),
                max(b1, b2),
            ]
        )
    if path is not None:
        _save(path, UNITS, rows)
    return {
        "exchange_samples": len(rows),
        "max_removed_linf": float(max(r[-4] for r in rows)),
        "max_bound_excess": float(max(r[-4] - r[-3] for r in rows)),
        "max_port_error": float(max(r[-2] for r in rows)),
        "max_balance_error": float(max(r[-1] for r in rows)),
    }


def validate_observations(notebook: Path) -> dict:
    """Verify a caller-supplied author notebook in memory. Export aggregates only."""
    from experiments.track_f.thermal.check_sources import parse_display

    cfg = json.loads((HERE / "input.json").read_bytes())
    spec = cfg["optional_notebook"]
    raw = notebook.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != spec["sha256"]:
        raise ValueError("unrecognized dissertation notebook")
    cell = json.loads(raw)["cells"][spec["source_cell"]]
    display = "".join(cell["outputs"][0]["data"]["text/plain"])
    text_sha = hashlib.sha256(display.encode()).hexdigest()
    if text_sha != spec["display_sha256"]:
        raise ValueError("unrecognized display")
    features = ["ambient", "coolant", "u_d", "u_q", "motor_speed", "i_d", "i_q", "torque"]
    targets = ["pm", "stator_yoke", "stator_tooth", "stator_winding"]
    data = np.array(parse_display(display, ["profile_id", *features, *targets]))
    if data.shape != (20, 14) or not np.array_equal(data[:, 1], np.repeat([17, 71], 10)):
        raise ValueError("unexpected observation windows")
    profiles = {pid: data[data[:, 1] == pid, 4:10] for pid in (17, 71)}
    demo_train = set(profiles) - set(cfg["demo"]["test_profiles"])
    paper_train = set(profiles).difference(*FOLDS.values())
    all_data = fit_scaler(profiles, TORCH)
    matched = fit_scaler(profiles, MEASURED, demo_train)
    train = fit_scaler(profiles, MEASURED, paper_train)
    all_features = demo_features(features, data[:, 2:10], all_data)
    train_features = demo_features(features, data[:, 2:10], train)
    return {
        "doi": cfg["doi"],
        "notebook_sha256": sha,
        "display_sha256": text_sha,
        "rounded_windows": len(profiles),
        "demo_train_windows": len(demo_train),
        "article_train_windows": len(paper_train),
        "demo_test_windows": len(profiles) - len(demo_train),
        "demo_train_and_all_equal": bool(np.array_equal(matched, all_data)),
        "scale_channels_changed_article_split": int(np.count_nonzero(train != all_data)),
        "max_normalized_feature_change": float(np.max(abs(train_features - all_features))),
        "exchange": _trace(cfg, data[:, [10, 11, 12, 13, 2, 3]]),
        "full_measurements_verified": False,
        "weights_used": False,
    }


def run(output: Path) -> dict:
    cfg = json.loads((HERE / "input.json").read_bytes())
    previous = json.loads((HERE.parents[1] / "thermal/input.json").read_bytes())
    t, native_units, native_metrics, native_checks = native_alignment(
        cfg["demo"], previous["native_component"], output
    )
    obs, design = cfg["observations"], cfg["design"]
    m = _architectures(cfg, previous, output / "architecture.csv")
    m.update(_plot(obs["figure10"], output / "figure10.csv"))
    m.update(_trace(cfg, t, output / "trace.csv"))
    m.update(native_metrics)
    return {
        "scope": "Conditional model sizes and Fig. 10 digitization. Fixed median exchange "
        "and separate PyTorch, MATLAB and strict protocol tests on synthetic OEAL thermal "
        "ports. No learned weights, fitted trajectory or reproduced accuracy.",
        "native_trace": "native_alignment.csv",
        "native_units": native_units,
        "native_scope": "Only the four target seeds are blind in the strict blind mode. "
        "All modes receive the same case and sink boundary histories and physical powers.",
        "native_time_semantics": "time_s indexes current input and torch_pre. next_time_s "
        "indexes native_next, torch_next_pre and all post-update outputs. Powers and "
        "ambient are held over each 0.5 s interval. Only starting boundaries enter the update.",
        "missing": [
            "Exact trial definitions, pruning convention and FLOP accounting for Table 3",
            "Article checkpoints, fold and seed provenance, and complete DOI-versioned recordings",
            "Samplewise conductances, losses and fitted inverse capacities",
        ],
        "metrics": m,
        "checks": {
            **native_checks,
            "demo_summaries": obs["demo_trainable_counts"] == [[m["demo_parameters"]] * 3] * 2,
            "active_minima": m["minima_9_14_15"][:2]
            == [design["pruned_min"], design["unpruned_min"]],
            "compact_enumeration": m["compact_counts_9_14_15"] == [2, 1, 2],
            "hpo_unresolved": m["hpo_gap"] == 14 and m["hpo_14_parameters"] == 1508,
            "reported_ops_separate": m["hpo_15_arithmetic_ops"] == design["hpo_flops"]
            and m["compact_flops_match_count"] == 0,
            "column_readback": m["digitized_sizes"] == [50, 60, 64, 69, 74, 83]
            and m["digitized_pruned"] == [1, 0, 1, 1, 0, 1],
            "red_ring_readback": abs(m["hpo_gap_1525_px"]) < 1
            and abs(m["hpo_center_mse_k2"] - 2.87) < 0.03,
            "exchange_equivalence": m["max_port_error"] < 1e-13,
            "reciprocal_balance": m["max_balance_error"] < 1e-13,
            "omitted_link_bound": m["max_bound_excess"] <= 1e-13,
        },
        "units": UNITS,
        "time_semantics": "Each row is an independent normalized exchange evaluation on "
        "the native six-temperature reference at time_s, from 0 to 100 s at 0.5 s spacing. "
        "native_alignment.csv has one transition per interval with one-based raw rows.",
    }
