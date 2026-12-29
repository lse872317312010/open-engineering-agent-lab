"""Post-hoc Fig. 4 readback. No raw simulator samples or reconstructed control law."""

import json
import math
from fractions import Fraction as Q
from pathlib import Path

import numpy as np

from experiments.track_f.wrobel.model import Mechanics, _csv
from experiments.track_f.wrobel.reference import mechanical

HERE = Path(__file__).parent


def boxes(raw, config, paper):
    """Keep y values as integer numerators with denominator equal to frame height."""
    case = paper["test1"]
    graph = case["fig4_reading"]
    if raw["rendered_sha256"] != graph["rendered_sha256"]:
        raise ValueError("chart and source differ")
    height, width = config["height_px"], config["width_px"]
    data = np.asarray(raw["tests"])
    if (data.shape != (3, width-1, 8) or height != 164 or width != 241
            or data.dtype.kind not in "iu" or np.max(data) > 1000 or np.min(data) < 0):
        raise ValueError("unexpected frame geometry or range")
    zero = np.array(config["top_px"])+np.array([height, height, height//2, height//2])
    factor = np.array([1, 1, 6, 6])
    low = (zero-data[:, :, 1::2])*factor
    high = (zero-data[:, :, ::2])*factor
    if np.any(low > high):
        raise ValueError("inverted ink box")
    # Exact on the chosen scale. A centered half-bin at x=120.5 separates the loads.
    before, after = [Q(str(x))*height for x in
                     (case["initial_pu"][-1], graph["post_load_pu"])]
    if (before.denominator != 1 or after.denominator != 1 or graph["jump_s"] != .5
            or graph["duration_s"] != 1):
        raise ValueError("mapped direction or timebase")
    load = np.where(np.arange(1, width)*2 < width, int(before), int(after))
    return low, high, load, factor


def _ratio_bound(j, k, mask, pairs, upper):
    """Extremize k/j with an exact cross-product check of the winning index."""
    ids = np.flatnonzero(mask)
    if not len(ids):
        raise ValueError("unbounded time constant on these frames")
    # A float nominates the index, then all comparisons are proved in integer arithmetic.
    index = ids[(np.argmin if upper else np.argmax)(k[ids]/j[ids])]
    num, den = int(k[index]), int(j[index])
    if max(abs(num), abs(den), int(max(abs(k))), int(max(abs(j)))) >= 2**30:
        raise OverflowError("unsafe cross-products")
    diff = k[ids]*den-j[ids]*num  # all products j[ids]*den are positive
    if np.any(diff < 0 if upper else diff > 0):
        raise ArithmeticError("extremum check failed")
    row = index % len(pairs[0])
    return Q(num, den), [int(v[row]+1) for v in pairs] + [int(index >= len(pairs[0]))]


def constrain(lo, hi, load, width, index, stand_time):
    """For every a<b test integral balance as two inequalities J*T <= K."""
    a, b = np.triu_indices(len(load), 1)
    num, sub = [(3, 2), (2, None), (0, 1)][index]
    low = lo[:, num]-(load if sub is None else hi[:, sub])
    high = hi[:, num]-(load if sub is None else lo[:, sub])

    def area(x):
        # Sums over full intermediate bins and two half bins, times 2*width*height.
        center = 2*np.cumsum(x)-x
        return center[b]-center[a]

    k = np.r_[-area(low), area(high)]
    j = 2*width*np.r_[lo[a, index]-hi[b, index], lo[b, index]-hi[a, index]]
    if np.any((j == 0) & (k < 0)):
        raise ValueError("impossible zero-coefficient strip")
    lower, pair1 = _ratio_bound(j, k, j < 0, (a, b), False)
    upper, pair2 = _ratio_bound(j, k, j > 0, (a, b), True)
    value = Q(str(stand_time))
    violations = int(np.sum(j*value.numerator > k*value.denominator))
    if (lower <= value <= upper) != (violations == 0):
        raise ArithmeticError("interval vs individual constraints")
    return lower, upper, pair1+pair2, len(a), violations


def _native(plant, stand, state, free, current, nxt, duration, n):
    """Two half bins, each with constant plotted column-midpoint torque, no fitted offset."""
    exact, held = state.copy(), plant.to_si(state)
    for point in (current, nxt):
        me, ml = point
        exact[-1] = ml
        exact = mechanical(stand, exact, me, duration)
        for _ in range(n):
            held = plant.advance(held, me, ml, duration/n)
            free = plant.advance(free, me, ml, duration/n)
    return plant.from_si(held, nxt[1]), exact, free


def replay_columns(output, paper, data, lo, hi, load):
    """Compare native propagation, analytic propagation and visible ink, at image resolution."""
    height, width = data["chart"]["height_px"], data["chart"]["width_px"]
    stand = paper["stand"]
    plant = Mechanics(stand)
    duration = .5/width
    n = math.ceil(duration/paper["period_s"])
    values, summary = [], []
    peak = 0.
    for test, (lower, upper) in enumerate(zip(lo, hi, strict=True), 1):
        history = (lower+upper)/(2*height)
        signals = np.column_stack((history[:, 3], load/height))
        states = np.column_stack((history[:, :3], load/height))
        free = plant.to_si(states[0])
        rows, drift, hits = [], [], []
        for i in range(len(history)-1):
            held, analytic, free = _native(plant, stand, states[i], free, signals[i],
                                           signals[i+1], duration, n)
            peak = max(peak, float(np.max(abs(held-analytic))))
            observed = states[i+1, :3]
            independent = plant.from_si(free, signals[i+1, 1])[:3]
            values.append([test, i+2, (i+2)/width, *signals[i], *signals[i+1],
                           *observed, *held[:3], *analytic[:3], *independent])
            rows.append(abs(held[:3]-observed))
            drift.append(abs(independent-observed))
            hits.append((held[:3] >= lower[i+1, :3]/height) &
                        (held[:3] <= upper[i+1, :3]/height))
        summary.append({"test": test, "steps": len(rows), "reset_at_column_mae_pu":
                        np.mean(rows, axis=0).tolist(), "open_input_mae_pu":
                        np.mean(drift, axis=0).tolist(), "within_next_ink_count":
                        np.sum(hits, axis=0).tolist()})
    names = ["test", "x_right", "time_s", "me_left", "ml_left", "me_right", "ml_right"]
    names += [group+"_"+s for group in ("graph", "native", "analytic", "free")
              for s in ("w1", "w2", "ms")]
    _csv(output/"trace.csv", names, values)
    return {"max_native_analytic_pu": peak, "runs": summary,
            "halfbin_duration_s": duration, "substeps_per_halfbin": n}


def chart_replay(output, paper, data):
    raw = json.loads((HERE/"fig4.json").read_text())
    config = data["chart"]
    height, width = config["height_px"], config["width_px"]
    ref_speed = float(data["rules"]["figure4_ref_pu"])
    lo, hi, load, factor = boxes(raw, config, paper)
    states = ["w1", "w2", "ms", "me"]
    ref = np.full((len(load), 4), ref_speed)
    ref[:, 2:] = load[:, None]/height
    rows, mae = [], []
    for t, (low, high) in enumerate(zip(lo, hi, strict=True)):
        for k, (left, right) in enumerate(zip(low, high, strict=True), 1):
            rows.append([t+1, k, k/width, load[k-1]/height, *left/height, *right/height])
        lo_pu, hi_pu = low/height, high/height
        minimum = np.mean(np.maximum(0, np.maximum(lo_pu-ref, ref-hi_pu)), axis=0)
        maximum = np.mean(np.maximum(abs(lo_pu-ref), abs(hi_pu-ref)), axis=0)
        center = np.mean(abs((lo_pu+hi_pu)/2-ref), axis=0)
        for k, _state in enumerate(states):
            target = float(data["table1"][4*t+k][4])
            mae.append([t+1, k, minimum[k], center[k], maximum[k], target,
                        int(minimum[k] <= target <= maximum[k])])
    _csv(output/"graph_boxes.csv", ["test", "x", "time_s", "ml"]+
         [sign+"_"+s for sign in ("lo", "hi") for s in states], rows)
    _csv(output/"graph_mae.csv", ["test", "index", "box_min", "center", "box_max",
                                  "table1_ideal", "in_box"], mae)
    times = [paper["stand"][k] for k in ("t1_s", "t2_s", "tc_s")]
    rows, intervals = [], []
    for pad in config["pad_sensitivity_px"]:
        for index, t in enumerate(times):
            limits = []
            for test in range(3):
                info = constrain(lo[test]-factor*pad, hi[test]+factor*pad, load, width, index, t)
                low, high, pair, count, failures = info
                limits.append([low, high])
                rows.append([pad, index, test+1, float(low), float(high), *pair, count, t,
                             failures])
            low, high = max(r[0] for r in limits), min(r[1] for r in limits)
            intervals.append({"pad_px": pad, "state": states[index],
                              "lower_s": str(low), "upper_s": str(high),
                              "range_s": [float(low), float(high)],
                              "stand_inside": low <= Q(str(t)) <= high})
    _csv(output/"graph_balance.csv",
         ["pad_px", "index", "test", "min_s", "max_s", "lower_a", "lower_b", "lower_side",
          "upper_a", "upper_b", "upper_side", "n_intervals", "stand_s", "violated_sides"], rows)
    return {
        "ink_intervals": int(lo.size), "visible_interior_columns_per_panel": width-1,
        "ideal_mae_in_graph_ranges": sum(r[-1] for r in mae),
        "whole_bin_balance": intervals,
        "windows_per_equation_test_padding": rows[0][-3],
        "center_sample": replay_columns(output, paper, data, lo, hi, load),
    }
