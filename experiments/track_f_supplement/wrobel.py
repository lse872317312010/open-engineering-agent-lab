"""Paired closed-loop timing check on OEAL's synthetic Track F fixture."""

import csv
import math
from hashlib import sha256
from itertools import product
from pathlib import Path

import numpy as np

from benchmarks import track_f_synthetic as b
from oeal import multiphysics

SOURCE = "b9843d6fa0f7708ac8f373e535bcb57f02abee00351963b579339f50f5caf2d9"
PLANT = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
REFERENCE = "a2ba55ed9944961302db0a5f7e320ded4c47a33ea2422456dce722ab54855a44"
ACTIONS = "e9b7abf35702494c9656698fd280c05ace7bb73cd3de3f05b153263c2bbeb989"
UV = np.array(list(product(b.MOVES, repeat=2)))


def held(x, u):
    """Independent momentum/oscillator identity for validation only."""
    w, v, s, load = np.moveaxis(x, -1, 0)
    freq = math.sqrt((1/b.T1+1/b.T2)/b.TC)
    sin, cos = math.sin(freq*b.H), math.cos(freq*b.H)
    center = (b.T2*u+b.T1*load)/(b.T1+b.T2)
    mean = (b.T1*w+b.T2*v+(u-load)*b.H)/(b.T1+b.T2)
    diff = (w-v)*cos - (s-center)*freq*b.TC*sin
    shaft = center + (s-center)*cos + (w-v)*sin/(freq*b.TC)
    return np.stack((mean+b.T2*diff/(b.T1+b.T2), mean-b.T1*diff/(b.T1+b.T2),
                     shaft, np.broadcast_to(load, np.shape(mean))), axis=-1)


def trials(x, target, choice):
    u, v = UV.T
    p = held(x, u)
    q = held(p, v)
    y = np.stack([p, q, held(q, v)], axis=1)
    speed = .8 - abs(y[:, :, :2]).max(axis=(1, 2))
    shaft = .6 - abs(y[:, :, 2]).max(axis=1)
    cost = (3*(y[:, :, 0]-target)**2 + 6*(y[:, :, 1]-target)**2
            + .5*y[:, :, 2]**2).sum(axis=1) + .03*(u*u+2*v*v)
    feasible = np.flatnonzero(np.minimum(speed, shaft) >= 0)
    if len(feasible):
        j = min(feasible, key=lambda i: (cost[i], u[i], v[i]))
        if (choice is None or choice[1:] != (u[j], v[j])
                or not abs(choice[0]-cost[j]) < 1e-12):
            raise ValueError("native decision differs from independent cost ranking")
    elif choice is not None:
        raise ValueError("infeasible command issued")
    return y, speed, shaft, feasible


def states(prefix, x):
    return {f"{prefix}_{name}_pu": float(x[i]) for i, name in enumerate(("w1", "w2", "shaft",
                                                                         "load"))}


def simulate(fused, delayed):
    """Each case reselects its own moves. Only the observer receives a delayed command."""
    gain = b.observation_gain()
    banks = np.array([[0., 0., m, m] for m in (-.3, 0., .3)])
    costs = np.full(3, .01)
    plant = b.as_native(np.zeros(4))
    previous = 0.
    rows, rejected = [], []
    for k in range(250):
        load, target = (.2 if k >= 80 else 0.), (.2 if k >= 10 else 0.)
        y = b.from_native(plant, load)
        alpha = 1/costs
        alpha /= sum(alpha)
        estimate = alpha @ banks if fused else banks[1].copy()
        choice = b.select_move(estimate, target)
        paths, speed, shaft, feasible = trials(estimate, target, choice)
        fields = dict(fused=int(fused), delayed=int(delayed), tick=k, time_s=k*b.H,
                      target_pu=target, **states("old", y), **states("est", estimate))
        if choice is None:
            for j, (u, v) in enumerate(UV):
                rejected.append(dict(**fields, first_pu=u, second_pu=v, speed_margin_pu=speed[j],
                                     shaft_margin_pu=shaft[j], pred1_shaft_pu=paths[j, 0, 2],
                                     pred2_shaft_pu=paths[j, 1, 2], pred3_shaft_pu=paths[j, 2, 2]))
            break
        cost, u, v = choice
        observed = previous if delayed else u
        j = int(np.flatnonzero((UV[:, 0] == u) & (UV[:, 1] == v))[0])
        pred = b.predict(estimate, (u, v, v))
        innovation = y[0]-banks[:, 0]
        costs = .97*costs+.03*abs(innovation)+1e-9
        banks += b.H*(banks @ b.A.T+observed*b.B+innovation[:, None]*gain)
        updated = 1/costs
        updated /= sum(updated)
        post_est = updated @ banks if fused else banks[1]
        plant = b.native_advance(plant, u, load)
        post = b.from_native(plant, load)
        rows.append(dict(
            **fields, next_time_s=(k+1)*b.H, applied_pu=u, second_pu=v, observer_pu=observed,
            candidates=len(feasible), cost=cost, post_est_load_pu=float(post_est[3]),
            **states("post", post), pred_speed_margin_pu=speed[j], pred_shaft_margin_pu=shaft[j],
            actual_speed_margin_pu=.8-max(abs(post[:2])), actual_shaft_margin_pu=.6-abs(post[2]),
            forecast_gap_pu=max(abs(pred-paths[j]).flat),
            native_gap_pu=max(abs(post-held(y, u))),
        ))
        previous = u
    return rows, rejected


def summary(rows):
    def col(key):
        return np.array([r[key] for r in rows])

    if not rows or not all(np.isfinite(col(name)).all() for name in rows[0]):
        raise ValueError("missing or nonfinite decisions")
    metrics = dict(
        steps=len(rows), speed_mae_pu=float(np.mean(abs(col("old_w2_pu")-col("target_pu")))),
        old_load_mae_pu=float(np.mean(abs(col("est_load_pu")-col("old_load_pu")))),
        post_load_mae_pu=float(np.mean(abs(col("post_est_load_pu")-col("old_load_pu")))),
        terminal_time_s=rows[-1]["next_time_s"],
        peak_native_gap_pu=float(max(col("native_gap_pu"))),
        peak_forecast_gap_pu=float(max(col("forecast_gap_pu"))),
    )
    for kind in ("pred", "actual"):
        speed, shaft = (col(f"{kind}_{x}_margin_pu") for x in ("speed", "shaft"))
        metrics[kind] = dict(speed_margin_pu=float(min(speed)), shaft_margin_pu=float(min(shaft)),
                             outside=int(sum(np.minimum(speed, shaft) < 0)))
    return metrics


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    return {k: "pu" if k.endswith("_pu") else "s" if k.endswith("_s") else "1" for k in rows[0]}


def old_reference(folder, rows):
    digest = sha256(bytes(int(2*r["applied_pu"]+2) for r in rows)).hexdigest()
    if digest != ACTIONS:
        raise ValueError("pristine fused control sequence changed")
    if folder is None:
        return {"action_sha256": digest, "full_rows_checked": 0}
    file = folder/"closed_loop.csv"
    if sha256(file.read_bytes()).hexdigest() != REFERENCE:
        raise ValueError("pristine replay digest mismatch")
    with file.open(newline="") as f:
        pairs = list(zip(rows, csv.DictReader(f), strict=True))
    # Directly shared columns plus the actual fused estimates in the legacy naming scheme.
    names = {k: k for k in rows[0] if k in pairs[0][1]}
    names.update({f"est_{k}_pu": f"fused_{k}_pu" for k in ("w1", "w2", "shaft", "load")})
    names["post_est_load_pu"] = "fused_post_load_pu"
    names["candidates"] = "feasible_pairs"
    gap = max(abs(a[k]-float(old[name])) for a, old in pairs for k, name in names.items())
    if not gap < 1e-12:
        raise ValueError("pristine fused comparison failed")
    return {"action_sha256": digest, "reference_sha256": REFERENCE, "full_rows_checked": len(pairs),
            "columns_checked": len(names), "peak_abs_difference": float(gap)}


def run(output, reference=None):
    if (Path(b.__file__).resolve() != Path("benchmarks/track_f_synthetic.py").resolve()
            or Path(multiphysics.__file__).resolve() != Path("src/oeal/multiphysics.py").resolve()
            or sha256(Path(multiphysics.__file__).read_bytes()).hexdigest() != PLANT
            or sha256(Path(b.__file__).read_bytes()).hexdigest() != SOURCE):
        raise ValueError("unexpected OEAL benchmark source")
    cases, steps, failures = {}, {}, []
    for method, timing in product(("classic", "fused"), ("same", "delayed")):
        name = f"{method}_{timing}"
        rows, rejected = simulate(method == "fused", timing == "delayed")
        steps[name] = rows
        cases[name] = summary(rows)
        if rejected:
            cases[name]["failure"] = dict(
                tick=len(rows), time_s=len(rows)*b.H, rejected=len(rejected),
                measured_shaft_pu=rejected[0]["old_shaft_pu"],
                min_pred3_shaft_pu=float(min(r["pred3_shaft_pu"] for r in rejected)),
            )
            failures.extend(rejected)
    n = min(map(len, steps.values()))
    original = old_reference(reference, steps["fused_same"])
    paired = list(zip(steps["classic_same"], steps["fused_same"], strict=True))
    checks = {
        "all_native_transitions": max(v["peak_native_gap_pu"] for v in cases.values()) < 2e-7,
        "analytic_selected_paths": max(v["peak_forecast_gap_pu"] for v in cases.values()) < 1e-12,
        "same_command_completed": len(paired) == 250,
        "delayed_no_fallback": len(failures) == 50 and n == 21
        and all(r["pred3_shaft_pu"] > .6 and abs(r["old_shaft_pu"]) < .6 for r in failures),
        "observer_command_epoch": all(
            r["observer_pu"] == ((rows[i-1]["applied_pu"] if i else 0.)
                                 if r["delayed"] else r["applied_pu"])
            for rows in steps.values() for i, r in enumerate(rows)),
        "attained_continuity": all(
            r["post_"+key+"_pu"] == nxt["old_"+key+"_pu"]
            for rows in steps.values() for r, nxt in zip(rows[:-1], rows[1:], strict=True)
            for key in ("w1", "w2", "shaft")),
    }
    if not all(checks.values()):
        raise ValueError(checks)
    output.mkdir(parents=True, exist_ok=False)
    units = {file: write(output/file, records) for file, records in (
        ("steps.csv", [r for rows in steps.values() for r in rows]), ("infeasible.csv", failures))}
    report = {
        "scope": "Synthetic closed-loop observer timing only. No paper performance admission.",
        "doi": "10.3390/en18236113", "paper_reproduced": False,
        "scientific_acceptance": "not_evaluated", "closed_loop_admission": "blocked",
        "native_reference_commit": "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f",
        "plant_sha256": PLANT,
        "benchmark_sha256": SOURCE, "reference": original, "checks": checks, "units": units,
        "time_semantics": "Old estimates select u,v,v with constraints at k+1..k+3. Only u acts. "
                          "Post at k+1 retains load[k]. Both delayed cases stop before issuing "
                          "a command at tick 21. Their metrics cover only 21 completed steps.",
        "cases": cases, "matched_steps": n,
        "matched_prefix": {key: summary(rows[:n]) for key, rows in steps.items()},
        "same_command_action_differences": sum(a["applied_pu"] != c["applied_pu"]
                                               for a, c in paired),
    }
    return report
