"""Read the released CSVs independently of all supplement generators. Run in OEAL."""

import json
from itertools import product
from pathlib import Path

import numpy as np

from benchmarks import track_f_synthetic as benchmark


def require(ok, label):
    if not ok:
        raise ValueError("supplemental numeric check failed: "+label)


def peak(a):
    return float(np.max(np.abs(a)))


def magnetic(tables, report):
    doc = json.loads(Path("examples/foc_step.json").read_bytes())
    m = doc["model"]
    r, p = m["stator_resistance_ohm"], m["pole_pairs"]
    current = doc["control"]["current_limit_a"]
    header, rows = tables["trace.csv"]
    require(header[19:22] == ["native_did_a_s", "native_diq_a_s", "rate_gap_a_s"], "columns")
    require(np.array_equal(rows[:, 0], np.repeat([0., .25], 8)), "saturation probes")
    errors = []
    for row in rows:
        alpha, d, q, speed, dd, dq, vd, vq, fd, fq, torque = row[:11]
        j = row[11:15].reshape(2, 2)
        require(d*d + q*q <= current**2 and np.linalg.eigvalsh(j)[0] >= .0002-1e-16, "domain")
        require(abs(j[0, 1]-j[1, 0]) < 1e-16, "reciprocity")
        require(abs(np.linalg.norm(row[19:21]-row[4:6])-row[21]) < 1e-9, "rate gap")
        # Differentiate the scalar co-energy directly, including the mixed partial.
        def coenergy(x, y, a=alpha):
            return (m["flux_linkage_wb"] * x + m["d_inductance_h"] *
                    ((x*x+y*y)/2 - a*(x*x+y*y/2)**2/(4*current**2)))

        def hessian(h, x=d, y=q, energy=coenergy):
            e = energy(x, y)
            xx = energy(x+h, y)+energy(x-h, y)-2*e
            yy = energy(x, y+h)+energy(x, y-h)-2*e
            xy = (energy(x+h, y+h)-energy(x-h, y+h)-energy(x+h, y-h)+energy(x-h, y-h))/4
            return np.array([[xx, xy], [xy, yy]]) / h**2

        independent = (4*hessian(.1)-hessian(.2))/3
        rhs = np.array([vd-r*d+p*speed*fq, vq-r*q-p*speed*fd])
        derivative = np.linalg.solve(j, rhs)
        shaft = 1.5*p*(fd*q-fq*d)
        storage = 1.5*np.array([d, q]) @ j @ row[19:21]
        residual = 1.5*(vd*d + vq*q - r*(d*d+q*q))-shaft*speed-storage
        errors.append([peak(independent-j), peak(derivative-[dd, dq]), abs(shaft-torque),
                       abs(residual-row[-1])])
    maxima = np.max(errors, axis=0)
    require(all(maxima < [1e-12, 1e-9, 1e-12, 1e-10]), "co-energy Hessian or balance")
    require(peak(rows[:8, 21]) < 1e-9 and peak(rows[8:, 21]) > 1000, "constant limit")
    require(report["metrics"]["frozen_rate_gap_a_s"] == peak(rows[8:, 21]), "peak mismatch")
    return dict(zip(["hessian_h", "rate_a_s", "torque_nm", "residual_w"], maxima, strict=True))


def thermal(tables, summary):
    train, test = tables["calibration.csv"][1], tables["holdout.csv"][1]
    required = np.zeros((12, 6))
    required[::2] = np.diag([8, 6, 1, 4, 2, .5])
    np.testing.assert_array_equal(train[:, 2:8], required)
    np.testing.assert_array_equal(test[:, 2:8], np.tile([20, 5, 2, 15, 0, 0], (200, 1)))
    np.testing.assert_array_equal(test[0, 8:14], [90, 80, 50, 110, 60, 40])
    for rows in (train, test):
        np.testing.assert_array_equal(rows[:, 0], .5*np.arange(len(rows)))
        np.testing.assert_array_equal(rows[:, 1], rows[:, 0]+.5)
        np.testing.assert_array_equal(rows[1:, 8:14], rows[:-1, 14:20])
    np.testing.assert_array_equal(train[:, 2:8].max(axis=0), summary["train_power_max_w"])
    design = np.c_[train[:, 8:14]-25, train[:, 2:8]]
    held = np.c_[test[:, 8:14]-25, test[:, 2:8]]
    require(np.linalg.matrix_rank(design) == 12 and np.linalg.matrix_rank(held) == 7, "rank")
    estimated = np.linalg.lstsq(design, train[:, 14:20]-25, rcond=None)[0]
    one_step_k = peak(held @ estimated + 25 - test[:, 14:20])
    require(one_step_k < 1e-8, "holdout")
    # Recalculate four internal state balances at every actual boundary and seed.
    g = np.array(summary["conductance_matrix_w_per_k"])
    c = np.array(summary["capacities_j_per_k"])
    s = [0, 1, 3, 4]
    truth = test[:, 14:20][:, s]
    scores = {}
    errors = []
    for offset, name in enumerate(("tnn", "oltem")):
        for seed in range(2):
            first = test[0, 8:14][s] if not seed else np.full(4, 25.)
            start = 20 + 8*offset + 4*seed
            post = test[:, start:start+4]
            old = test[:, 8:14].copy()
            old[:, s] = np.vstack([first, post[:-1]])
            rate = (test[:, 2:8]-(old-25) @ g.T)/c
            errors.append(peak(post-old[:, s]-.5*rate[:, s]))
            rmse = float(np.sqrt(np.mean((post-truth)**2)))
            record = next(v for v in summary["papers"].values() if v["operator"] == name)
            key = ("measured_rmse_k", "target_free_start_rmse_k")[seed]
            require(abs(record[key]-rmse) < 1e-12, "seed score")
            scores[name+"_"+key] = rmse
    shifted = test[:, 36:40]
    old = test[:, 8:14].copy()
    old[:, s] = np.vstack([truth[0], shifted[:-1]])
    errors.append(peak(shifted-old[:, s]-.5*((test[:, 2:8]-(old-25) @ g.T)/c)[:, s]))
    require(max(errors) < 1e-8, "Euler heat balance")
    return dict(one_step_k=one_step_k, max_euler_residual_k=max(errors), **scores)


def observer(tables, report):
    """Recheck timestamps, same-state action choice, delayed innovation and rejection sets."""
    keys, data = tables["steps.csv"]
    failed_keys, failures = tables["infeasible.csv"]
    pairs = set(product(benchmark.MOVES, repeat=2))
    worst = 0.
    for fused, delayed in product((0, 1), repeat=2):
        selected = data[(data[:, 0] == fused) & (data[:, 1] == delayed)]
        require(len(selected) == (21 if delayed else 250), "completed interval count")
        previous, y = 0., np.zeros(4)
        bank = np.array([[0., 0., t, t] for t in (-.3, 0., .3)])
        costs = np.full(3, .01)
        for k, row in enumerate(selected):
            r = dict(zip(keys, row, strict=True))
            y[3] = .2 if k >= 80 else 0.
            target = .2 if k >= 10 else 0.
            require(r["tick"] == k and r["time_s"] == k*.005 and r["target_pu"] == target
                    and r["next_time_s"] == (k+1)*.005, "control clock")
            estimate = np.average(bank, axis=0, weights=1/costs) if fused else bank[1]
            worst = max(worst, peak(y-row[5:9]), peak(estimate-row[9:13]))
            u, v = r["applied_pu"], r["second_pu"]
            command = previous if delayed else u
            require(command == r["observer_pu"] and (u, v) in pairs, "observer input epoch")
            chosen = benchmark.select_move(row[9:13], target)
            require(chosen is not None and chosen[1:] == (u, v)
                    and abs(chosen[0]-r["cost"]) < 1e-12, "candidate ranking")
            err = y[0]-bank[:, 0]
            costs = .97*costs + .03*abs(err) + 1e-9
            for i in range(3):
                bank[i] += .005*(benchmark.A @ bank[i] + benchmark.B*command
                                  + benchmark.observation_gain()*err[i])
            post = np.average(bank, axis=0, weights=1/costs) if fused else bank[1]
            worst = max(worst, abs(post[3]-r["post_est_load_pu"]))
            y = benchmark.from_native(benchmark.native_advance(benchmark.as_native(y), u, y[3]),
                                      y[3])
            worst = max(worst, peak(y-row[20:24]))
            require(min(r[f"{a}_{b}_margin_pu"] for a in ("pred", "actual")
                        for b in ("speed", "shaft")) >= 0, "negative margin")
            require(abs(.6-abs(y[2])-r["actual_shaft_margin_pu"]) < 1e-12, "shaft margin")
            previous = u
        if not delayed:
            continue
        rejected = failures[failures[:, 0] == fused]
        require(len(rejected) == 25 and set(map(tuple, rejected[:, 13:15])) == pairs, "coverage")
        for row in rejected:
            r = dict(zip(failed_keys, row, strict=True))
            require(r["tick"] == 21 and r["delayed"] == 1 and r["time_s"] == .105
                    and abs(r["old_shaft_pu"]) < .6, "failure epoch")
            worst = max(worst, peak(y-row[5:9]), peak(post-row[9:13]))
            u, v = r["first_pu"], r["second_pu"]
            pred = benchmark.predict(row[9:13], (u, v, v))
            require(pred[2, 2] > .6 and peak(pred[:, 2]-row[-3:]) < 1e-12,
                    "infeasible candidate")
    require(worst < 1e-10 and report["matched_steps"] == 21, "observer or plant")
    return {"state_max_pu": float(worst), "completed": len(data), "rejected": len(failures)}
