"""Audit the existing synthetic Track F benchmark with no change to its control loop.

The trace observes the exact legacy fixture. Closed-form calculations are checks
only. No paper controller or recovered gains are claimed.
"""

import csv
import json
import math
import sys
from hashlib import sha256
from itertools import product
from pathlib import Path

import numpy as np

H, T1, T2, TC = .005, .25, .3, .01
MOVES = (-1., -.5, 0., .5, 1.)
PAIRS = np.array(list(product(MOVES, repeat=2)))
REFERENCE = ("time_s,w1_pu,w2_pu,shaft_pu,load_pu,applied_pu,load_est_pu,classic_weight,"
             "target_pu,cost")
FIELDS = ("w1", "w2", "shaft", "load")


def _capture(bench):
    """Observe just three function returns on this thread. Copy arrays before mutation."""
    events, predictions = [], []
    predict, select, advance = (f.__code__ for f in
                                (bench.predict, bench.select_move, bench.native_advance))

    def record(frame, event, result):
        if event != "return":
            return
        code = frame.f_code
        if code is predict:
            predictions.append((frame.f_locals["moves"], result.copy()))
        elif code is select:
            local, loop = frame.f_locals, frame.f_back.f_locals
            events.append(dict(x=local["x"].copy(), target=local["target"], chosen=result,
                               candidates=tuple(local["candidates"]), paths=tuple(predictions),
                               pre=tuple(loop[k].copy() for k in ("banks", "banks_stale", "costs")),
                               alpha=loop["alpha"].copy(), y=loop["y"].copy()))
            predictions.clear()
        elif code is advance:
            loop = frame.f_back.f_locals
            events[-1].update(
                post=tuple(loop[k].copy() for k in ("banks", "banks_stale", "costs")),
                previous=loop["previous"], command=frame.f_locals["u"],
                held=frame.f_locals["load"], after=result.copy(),
            )

    previous = sys.getprofile()
    sys.setprofile(record)
    try:
        summary, rows = bench.mechanical_probe()
    finally:
        sys.setprofile(previous)
    if len(events) != 251 or len(rows) != 250 or predictions:
        raise ValueError("expected 250 transitions followed by one infeasibility probe")
    return events, summary, np.asarray(rows)


def _gap(actual, expected, name, tol=1e-11):
    a, b = np.asarray(actual), np.asarray(expected)
    if a.shape != b.shape:
        raise ValueError(f"{name} shape")
    error = float(np.max(np.abs(a-b)))
    if not error <= tol:
        raise ValueError(f"{name} mismatch, maximum {error}")
    return error


def _mechanical(x, u):
    """Momentum and the relative oscillator under a single held input and load."""
    w, v, s, load = np.moveaxis(x, -1, 0)
    freq = math.sqrt((1/T1+1/T2)/TC)
    sine, cosine = math.sin(freq*H), math.cos(freq*H)
    center = (T2*u+T1*load)/(T1+T2)
    mean = (T1*w+T2*v+(u-load)*H)/(T1+T2)
    rel = (w-v)*cosine - (s-center)*freq*TC*sine
    torque = center + (s-center)*cosine + (w-v)*sine/(freq*TC)
    return np.stack((mean+T2*rel/(T1+T2), mean-T1*rel/(T1+T2), torque,
                     np.broadcast_to(load, np.shape(mean))), axis=-1)


def _margin(x):
    z = np.abs(x)
    return min(.8 - np.max(z[..., :2]), .6 - np.max(z[..., 2]))


def _candidates(k, event, evidence):
    x, target = event["x"], event["target"]
    u, v = PAIRS.T
    first = _mechanical(x, u)
    second = _mechanical(first, v)
    paths = np.stack((first, second, _mechanical(second, v)), axis=1)
    w, load_speed, shaft = paths[:, :, :3].transpose(2, 0, 1)
    costs = (3*(w-target)**2 + 6*(load_speed-target)**2 + .5*shaft**2).sum(axis=1)
    costs += .03*(u**2+2*v**2)
    speed_margin = .8-np.max(abs(paths[:, :, :2]), axis=(1, 2))
    shaft_margin = .6-np.max(abs(shaft), axis=1)
    ok = np.minimum(speed_margin, shaft_margin) >= 0
    moves, observed = zip(*event["paths"], strict=True)
    _gap(moves, np.c_[u, v, v], "move order", 0)
    peak = _gap(observed, paths, "three-step forecast")
    accepted = [(costs[i], u[i], v[i]) for i in np.flatnonzero(ok)]
    if not accepted:
        if event["chosen"] is not None or event["candidates"] or k != 250:
            raise ValueError("empty candidate set")
        return None
    _gap(event["candidates"], accepted, "accepted costs")
    chosen = min(accepted)
    if event["chosen"] is None or event["chosen"][1:] != chosen[1:]:
        raise ValueError("selected move pair")
    _gap(event["chosen"][0], chosen[0], "optimal cost")
    picked = int(np.flatnonzero((u == chosen[1]) & (v == chosen[2]))[0])
    for j, y in enumerate(paths):
        evidence.append([k, j, u[j], v[j], int(ok[j]), int(j == picked), costs[j],
                         speed_margin[j], shaft_margin[j], *y[:, :3].flat])
    return observed[picked], len(accepted), peak


def _bank(banks, command, measured):
    """Direct scalar observer equations for the benchmark's synthetic a=.8 and p=35."""
    w, v, s, load = banks.T
    error = measured - w
    a, p = .8, 35.
    rate = np.column_stack([
        (command-s)/T1 + 4*a*p*error,
        (s-load)/T2 + 4*a*p*T1*(TC*T2*p*p-1)/T2*error,
        (w-v)/TC + ((1+T1/T2)/TC-T1*(4*a*a+2)*p*p)*error,
        -T1*T2*TC*p**4*error,
    ])
    return banks + H*rate


def _weights(cost):
    inverse = np.reciprocal(cost)
    return inverse / inverse.sum()


def _states(role, vector):
    return {f"{role}_{field}_pu": value for field, value in zip(FIELDS, vector, strict=True)}


def _write(path, units, rows):
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(units)
        writer.writerows(rows)


def _reference(folder):
    summary = json.loads((folder / "summary.json").read_bytes())
    if (summary["scope"], summary["scientific_acceptance"], summary["closed_loop_admission"]) != (
            "synthetic-only", "not_evaluated", "blocked"):
        raise ValueError("reference scope")
    with (folder / "mechanical.csv").open() as f:
        if f.readline().strip() != REFERENCE:
            raise ValueError("mechanical columns")
        data = np.loadtxt(f, delimiter=",", comments=None)
    if data.shape != (250, 10) or not np.isfinite(data).all():
        raise ValueError("mechanical sample count or values")
    return summary["Wrobel"], data


def _tick(k, event, ref, after, before, choices):
    pred, count, path_gap = _candidates(k, event, choices)
    y = event["y"]
    actual = after[k]
    old_load = .2 if k >= 80 else 0.
    target = .2 if k >= 10 else 0.
    _, u, v = event["chosen"]
    prev = 0. if k == 0 else ref[k-1, 5]
    _gap([event["held"], y[3], event["target"], event["command"], event["previous"]],
         [old_load, old_load, target, u, prev], "load, target or actuator clock", 0)
    _gap(y[:3], after[k-1, :3] if k else np.zeros(3), "attained-to-old continuity", 0)
    old, lag, cost = event["pre"]
    new, stale, updated = event["post"]
    for a, b in zip(event["pre"], before, strict=True):
        _gap(a, b, "observer continuity", 0)
    w = _weights(cost)
    x = w @ old
    _gap(event["alpha"], w, "old fusion weights")
    _gap(event["x"], x, "old fused estimate")
    _gap(ref[k], [k*H, *y, u, x[3], w[1], target, event["chosen"][0]], "reference row")
    _gap(updated, .97*cost+.03*abs(y[0]-old[:, 0])+1e-9, "innovation smoothing")
    same_gap = _gap(new, _bank(old, u, y[0]), "simultaneous observer")
    stale_gap = _gap(stale, _bank(lag, prev, y[0]), "stale observer")
    post_w = _weights(updated)
    next_x = post_w @ new
    # This is retrospective. At k=249 there is no new controller decision.
    future = after[k:k+3]
    exact = _mechanical(y, u)
    native_gap = _gap(actual, exact, "attained plant", 2e-7)
    return {
        "tick": k, "time_s": k*H, "next_time_s": (k+1)*H, "target_pu": target,
        "pred2_time_s": (k+2)*H, "pred3_time_s": (k+3)*H,
        "load_pu": old_load, "applied_pu": u, "second_pu": v, "stale_command_pu": prev,
        "cost": event["chosen"][0], "feasible_pairs": count,
        **_states("old", y), **_states("fused", event["x"]),
        **_states("pred1", pred[0]), **_states("pred2", pred[1]), **_states("pred3", pred[2]),
        **_states("post", actual), **_states("fused_post", next_x),
        "old_margin_pu": _margin(y), "fused_margin_pu": _margin(x),
        "predicted_margin_pu": _margin(pred), "attained_margin_pu": _margin(actual),
        "pred_speed_margin_pu": .8 - np.max(abs(pred[:, :2])),
        "pred_shaft_margin_pu": .6 - np.max(abs(pred[:, 2])),
        "future_count": len(future), "future_margin_pu": _margin(future),
        "same_old_load_pu": old[1, 3], "same_post_load_pu": new[1, 3],
        "stale_old_load_pu": lag[1, 3], "stale_post_load_pu": stale[1, 3],
        "post_load_old_weights_pu": w @ new[:, 3],
        "fusion_used_next_tick": int(k < 249),
        **{f"weight_{i}": w[i] for i in range(3)},
        **{f"post_weight_{i}": post_w[i] for i in range(3)},
        **{f"bank_{i}_load_pu": old[i, 3] for i in range(3)},
        **{f"bank_{i}_post_load_pu": new[i, 3] for i in range(3)},
        "analytic_path_gap_pu": path_gap, "native_gap_pu": native_gap,
        "observer_gap_pu": max(same_gap, stale_gap),
    }


def _measure(rows, reference):
    def values(key):
        return np.array([r[key] for r in rows])

    metrics = {"ticks": len(rows), "candidate_pairs": len(rows)*len(PAIRS),
               "feasible_pairs": int(sum(values("feasible_pairs"))),
               "complete_receding_horizons": int(sum(values("future_count") == 3))}
    for signal in ("old", "fused", "predicted", "attained", "future"):
        margin = values(signal+"_margin_pu")
        metrics[signal+"_min_margin_pu"] = float(margin.min())
        metrics[signal+"_outside"] = int(sum(margin < 0))
    for signal in ("same_old", "stale_old", "same_post", "stale_post", "fused", "fused_post"):
        metrics[signal+"_load_mae_pu"] = float(np.mean(abs(
            values(signal+"_load_pu")-values("load_pu")
        )))
    for signal in ("native", "observer", "analytic_path"):
        metrics[signal+"_max_gap_pu"] = float(max(values(signal+"_gap_pu")))
    metrics.update(
        terminal_time_s=rows[-1]["next_time_s"],
        terminal_shaft_pu=rows[-1]["post_shaft_pu"],
        terminal_fused_load_pu=rows[-1]["fused_post_load_pu"],
        post_reweight_peak_pu=float(max(abs(
            values("fused_post_load_pu")-values("post_load_old_weights_pu")
        ))),
        min_feasible_pairs=int(min(values("feasible_pairs"))),
        max_old_shaft_pu=float(max(abs(values("old_shaft_pu")))),
        max_attained_shaft_pu=float(max(abs(values("post_shaft_pu")))),
        max_predicted_shaft_pu=float(.6 - min(values("pred_shaft_margin_pu"))),
    )
    _gap([metrics["same_post_load_mae_pu"], metrics["stale_post_load_mae_pu"],
          metrics["max_old_shaft_pu"], metrics["native_max_gap_pu"]],
         [reference["load_mae_same_epoch"], reference["load_mae_stale_epoch"],
          reference["max_actual_shaft_pu"], reference["forecast_native_rk4_max_error"]],
         "published benchmark diagnostics")
    for field in FIELDS:
        _gap(values(f"fused_post_{field}_pu")[:-1], values(f"fused_{field}_pu")[1:],
             "post fusion effective on next decision")
    return metrics


def audit(benchmark, reference_dir: Path, output: Path) -> dict:
    """Match the legacy closed loop and audit all trials with a second mechanical formula."""
    receipt, reference = _reference(reference_dir)
    events, summary, replay = _capture(benchmark)
    if receipt != summary:
        raise ValueError("synthetic mechanical summary differs")
    _gap(reference, replay, "replayed mechanical rows", 0)
    rejected = events.pop()
    _gap(rejected["x"], [2, 2, 2, 0], "impossible-state input", 0)
    if _candidates(250, rejected, []) is not None:
        raise ValueError("impossible-state probe accepted")
    after = np.stack([benchmark.from_native(e["after"], e["held"]) for e in events])
    banks = np.array([[0, 0, m, m] for m in (-.3, 0., .3)])
    before = (banks, banks, np.full(3, .01))
    choices, rows = [], []
    for k, event in enumerate(events):
        rows.append(_tick(k, event, reference, after, before, choices))
        before = event["post"]
    metrics = _measure(rows, receipt)
    fields = ["tick", "trial", "first_pu", "second_pu", "accepted", "selected",
              "analytic_cost", "speed_margin_pu", "shaft_margin_pu"]
    fields += [f"pred{i}_{name}_pu" for i in (1, 2, 3) for name in FIELDS[:3]]
    units = {k: "pu" if k.endswith("_pu") else "s" if k.endswith("_s") else "1"
             for k in rows[0]}
    candidate_units = {k: "pu" if k.endswith("_pu") else "1" for k in fields}
    _write(output / "closed_loop.csv", units, [r.values() for r in rows])
    _write(output / "candidates.csv", candidate_units, choices)
    return {
        "scope": "Existing synthetic OEAL finite-alphabet controller and observer benchmark only.",
        "benchmark_sha256": sha256(Path(benchmark.__file__).read_bytes()).hexdigest(),
        "scientific_acceptance": "not_evaluated", "closed_loop_admission": "blocked",
        "units": units, "candidate_units": candidate_units,
        "time_semantics": (
            "250 old states at 5 ms. Decision uses old weights and banks. Forecast constraints "
            "cover steps 1, 2 and 3 with moves u,v,v, holding estimated load. Only u is applied. "
            "The same and stale banks both sense old w1, using u and previous u respectively. "
            "Post states are at next_time_s before the next load change. Updated fusion feeds "
            "the following decision except at 1.25 s, where it is diagnostic. Future margins "
            "use up to three actual receding steps. Load errors compare to this interval's load. "
            "The final decision predicts to 1.260 s but the last attained state is at 1.250 s."
        ),
        "metrics": metrics,
        "checks": {
            "legacy_reference": summary["steps"] == len(rows) == 250,
            "analytic_coverage": (len(choices) == 6250
                                  and metrics["analytic_path_max_gap_pu"] < 1e-11),
            "predicted_feasible": metrics["predicted_outside"] == 0,
            "genuine_negative_case": bool(summary["impossible_case_rejected"]),
            "sampled_plant": metrics["native_max_gap_pu"] < 2e-7,
            "observer_epochs": metrics["observer_max_gap_pu"] < 1e-11,
            "stale_negative_control": (
                metrics["stale_post_load_mae_pu"] > metrics["same_post_load_mae_pu"]
            ),
            "post_fusion_changes": metrics["post_reweight_peak_pu"] > 0,
            "terminal_included": metrics["terminal_time_s"] == 1.25,
        },
    }
