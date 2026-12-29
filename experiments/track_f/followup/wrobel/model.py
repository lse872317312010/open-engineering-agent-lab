"""Post-hoc load and shaft error bounds, graphical replay and prediction sensitivity."""

import json
from pathlib import Path

import numpy as np

from experiments.track_f.audit import bound_inputs
from experiments.track_f.followup.wrobel.bounds import kernels, normalize, sweep
from experiments.track_f.followup.wrobel.graph import chart_replay
from experiments.track_f.followup.wrobel.horizon import forecast
from experiments.track_f.followup.wrobel.native import native_loop
from experiments.track_f.followup.wrobel.ratios import check_tables
from experiments.track_f.wrobel.model import _csv
from experiments.track_f.wrobel.reference import ackermann
from oeal.paper_pipeline import _write_json

HERE = Path(__file__).resolve().parent
NAMES = ("load_zero", "load_split", "scaled_load_inf", "shaft_inf", "shaft_split",
         "shaft_from_load", "forced_kernel")


def compare_kernels(paper, rows, scale):
    """Separate unscaled construction, and the forced-convolution identity."""
    _, _, closed = ackermann(paper["stand"], paper["test1"])
    F = np.eye(4)+paper["period_s"]*closed
    powers = np.stack([np.linalg.matrix_power(F, k) for k in range(len(rows))])
    x = np.asarray(rows, dtype=float).mean(axis=-1)/scale
    ref = np.column_stack((powers[:, 3, 3], powers[:, 3, 2]+powers[:, 3, 3], powers[:, 3, 2],
                           powers[:, 2, 2], powers[:, 2, 2]+powers[:, 2, 3], powers[:, 2, 3]))
    # Force the reduced system by L of a unit step, with no initial (Y,S,V).
    conv = np.r_[0., np.convolve(x[:, 0], x[:, 6])[:len(x)-1]]
    return float(np.max(abs(x[:, :6]-ref))), float(np.max(abs(conv-ref[:, 5])))


def run(output: Path):
    data = json.loads((HERE/"input.json").read_text())
    profile, source, paper = bound_inputs("wrobel")
    if data["doi"] != profile["doi"]:
        raise ValueError("Wróbel DOI")
    ratios, witnesses = check_tables(data, paper, output)
    _write_json(output/"ratio_witnesses.json", witnesses)
    rules = data["rules"]
    scale = rules["scale"]
    count = max(a+b for a, b in rules["windows"])
    matrix, h, split = normalize(paper)
    rows = list(kernels(paper, count, scale))
    columns = ["tick"]+[k+"_"+side for k in NAMES for side in ("lo", "hi")]
    _csv(output/"kernels.csv", columns,
         [[i, *[v for pair in row for v in pair]] for i, row in enumerate(rows)])
    sensitivity, fields, table = sweep(paper, data, rows)
    _csv(output/"release.csv", fields, table)
    _write_json(output/"bounds.json", {
        "comparison_split_s2": str(split), "period_s": str(h), "integer_scale": scale,
        "normalized_map": [[str(x) for x in row] for row in matrix],
        "conventions": sensitivity,
    })
    match, forced = compare_kernels(paper, rows, scale)
    graph = chart_replay(output, paper, data)
    prediction = forecast(output, paper)
    native_units, native = native_loop(output, data, paper, source)
    reference = sensitivity[0]
    release = [r["sufficient_first_change_tick"] for r in sensitivity]
    units = {"test": "1", "x_right": "px", "time_s": "s",
             "me_left": "pu", "ml_left": "pu", "me_right": "pu", "ml_right": "pu"}
    units.update({group+"_"+s: "pu" for group in ("graph", "native", "analytic", "free")
                  for s in ("w1", "w2", "ms")})
    return {
        "scope": "Ideal magenta Fig. 4 ink boxes, open-input OEAL mechanical replay, "
                 "input-affine prediction and conditional Eq. (26) exclusion for fixed T>0.",
        "missing": [
            "Actual simulator time constants, sampling schedule, sensor noise and load records.",
            "State update ordering, resets, fusion window, power, gains and zero handling.",
            "Prediction clock, output selection, weights, hold, terminal terms and explicit law.",
        ],
        "time_semantics": "Three distinct Figure 4 tests. Interior column midpoints x/241 s. "
                          "First interval starts at 1/241 s. One-step and uninterrupted RK4 "
                          "replays of graph-derived held torque. Separate observer ticks 500 us.",
        "units": units, "native_units": native_units, "native_trace": "native.csv",
        "native": native,
        "native_time_semantics": "Restart each test. 0..1999 at k/2000 s, before plant and bank "
                                 "updates. Test-specific magenta torque, ideal load reading, "
                                 "measured drive speed feeds the Euler bank. No feedback law.",
        "checks": {
            "native_one_second_analytic": native["native_max_vs_analytic_pu"] < 3e-7,
            "generated_vs_dual": native["compiled_max_vs_dual_pu"] < 1e-10,
            "bank_affine_center": native["bank_center_residual_pu"] < 1e-10,
            "stale_command_changes_estimate": all(
                c["peak_stale_minus_same_pu"] > 1e-3 for c in native["cases"]),
            "interval_kernel_recheck": match <= 1e-10,
            "forced_kernel_convolution": forced <= 1e-10,
            "adjacent_integer_endpoints": all(
                0 <= b-a <= 1 for row in rows for a, b in row),
            "native_graph_vs_closed_form": graph["center_sample"]["max_native_analytic_pu"] < 1e-8,
            "native_affine_columns": prediction["max_affine_reconstruction_pu"] < 1e-12,
            "native_forecast_vs_closed_form": prediction["max_native_analytic_pu"] < 1e-8,
            "table_percentage_coverage": all(ratios[r]["percentage_count"] == 28
                                             for r in ("nearest", "truncation")),
        },
        "metrics": {"kernel_vs_unscaled_max": match, "convolution_max": forced,
                    "comparison_split_s2": float(split), **reference["numeric"],
                    "all_six_incompatible": all(r["conditional_incompatibility"]
                                                for r in sensitivity),
                    "sufficient_first_change_ticks": release,
                    "latest_sufficient_tick": max(release) if None not in release else None},
        "source_comparison": {"graph": graph, "prediction": prediction, "tables": ratios},
    }
