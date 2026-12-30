"""Reciprocal relative-capacity test on the exact TNN measured split; not TNN inference."""
import argparse
import json
from itertools import combinations
from pathlib import Path

import numpy as np

from benchmarks import f_tnn_real_data as base
from benchmarks.paper_replay_evidence import archive_stream, digest, publish

DOI = "10.1016/j.engappai.2022.105537"
EDGES = tuple(combinations(range(4), 2))
CAP_LIMIT = 100.
SCALE = .001


def windows(training, scales):
    """Same 60 s integral target and profile boundaries as the reference fit."""
    ids = training[:, -1].astype(int)
    if set(ids) & (base.TEST | base.VAL):
        raise ValueError("holdout passed to calibration")
    designs = [[] for _ in range(4)]
    targets = [[] for _ in range(4)]
    for pid in sorted(set(ids)):
        temp, bound, p = base.ports(training[ids == pid])
        n = (len(temp)-1)//120
        if not n:
            continue
        starts = np.arange(n)*120
        ends = starts+120

        def avg(x, n=n):
            return x[:n*120].reshape(n, 120, -1).mean(axis=1)

        for i in range(4):
            others = [j for j in range(4) if j != i]
            designs[i].append(np.c_[avg(temp[:, others]-temp[:, i, None]),
                                     avg(bound-temp[:, i, None]), avg(p/scales)])
            targets[i].append((temp[ends, i]-temp[starts, i])/(120*base.DT))
    return [(np.vstack(x), np.concatenate(y)) for x, y in zip(designs, targets, strict=True)]


def decode(z):
    """C_PM fixed to one; dimensionless relative C, no measured absolute watts."""
    c = np.r_[1., np.exp(z[:3])]
    g = np.zeros((4, 4))
    for k, (i, j) in enumerate(EDGES):
        g[i, j] = g[j, i] = z[3+k]*SCALE
    b = z[9:].reshape(4, 7)*SCALE
    a = g/c[:, None]
    np.fill_diagonal(a, -a.sum(axis=1)-b[:, :2].sum(axis=1))
    return c, g, a, b


def coefficients(a, b):
    return [np.r_[np.delete(a[i], i), b[i], -1.] for i in range(4)]


def fit_reciprocal(designs, a0, b0, cap_limit=CAP_LIMIT):
    """At most 500 nonlinear evaluations; QR preserves the training objective."""
    from scipy.optimize import least_squares

    if not np.isfinite(cap_limit) or cap_limit <= 1:
        raise ValueError("invalid relative capacity domain")
    compressed = []
    for x, y in designs:
        xy = np.c_[x, y]
        if len(y) < xy.shape[1] or not np.isfinite(xy).all():
            raise ValueError("insufficient finite training windows")
        compressed.append(np.linalg.qr(xy, mode="r"))

    def residual(z):
        _, _, a, b = decode(z)
        return np.concatenate([r @ col for r, col
                               in zip(compressed, coefficients(a, b), strict=True)])

    z0 = np.r_[np.zeros(3), [max(1e-7, (a0[i, j]+a0[j, i])/2/SCALE)
                              for i, j in EDGES], np.maximum(1e-7, b0.ravel()/SCALE)]
    zlo = np.r_[np.full(3, -np.log(cap_limit)), np.zeros(34)]
    zhi = np.r_[np.full(3, np.log(cap_limit)), np.full(34, np.inf)]
    fit = least_squares(residual, z0, bounds=(zlo, zhi), max_nfev=500,
                        ftol=1e-10, xtol=1e-10, gtol=1e-10)
    if not fit.success or not np.isfinite(fit.x).all():
        raise ValueError("bounded reciprocal calibration failed")
    c, g, a, b = decode(fit.x)
    direct = np.concatenate([np.c_[x, y] @ col for (x, y), col
                             in zip(designs, coefficients(a, b), strict=True)])
    if not np.isclose(np.dot(direct, direct), np.dot(fit.fun, fit.fun),
                      atol=1e-13, rtol=1e-9):
        raise ValueError("QR objective mismatch")
    return c, g, a, b, {"evaluations": fit.nfev, "optimality": float(fit.optimality),
                         "training_sse": float(np.dot(direct, direct)),
                         "capacity_bound": cap_limit,
                         "near_lower_or_upper_capacity_bound": [base.NAMES[i]
                             for i in range(1, 4) if c[i] <= 1.001/cap_limit
                             or c[i] >= .999*cap_limit]}


def reciprocity_audit(a, tol=1e-12):
    """One-sided positive edge cannot represent reciprocal conductance with C>0."""
    one_sided = []
    cycles = []
    for i, j in EDGES:
        if (a[i, j] > tol) != (a[j, i] > tol):
            one_sided.append([base.NAMES[i], base.NAMES[j]])
    for i, j, k in combinations(range(4), 3):
        f = a[i, j]*a[j, k]*a[k, i]
        r = a[j, i]*a[k, j]*a[i, k]
        if f > tol**3 and r > tol**3:
            cycles.append({"nodes": [base.NAMES[q] for q in (i, j, k)],
                           "log_product_ratio": float(np.log(f/r))})
    return {"one_sided_edges": one_sided, "positive_triangles": cycles}


def run(root, dataset):
    data = base.read_source(dataset)
    train, train_ids = base.train_only(data)
    if len(train) != 1_233_488 or len(train_ids) != 65:
        raise ValueError("source split mismatch")
    a0, b0, s, _ = base.fit(train)
    designs = windows(train, s)
    c, g, a, b, fit = fit_reciprocal(designs, a0, b0)
    c10, _, _, _, fit10 = fit_reciprocal(designs, a0, b0, cap_limit=10.)
    del train
    original_sse = sum(float(np.sum((x @ col[:-1]-y)**2))
                       for (x, y), col in zip(designs, coefficients(a0, b0), strict=True))
    if fit["training_sse"] < original_sse-1e-10:
        raise ValueError("unconstrained optimum unexpectedly worse")
    z0, _, _ = base.transition(a0, b0)
    z, series, gap = base.transition(a, b)
    balance = float(np.max(abs(c[:, None]*a-(c[:, None]*a).T)))
    stable = max(np.linalg.eigvals(a).real) < 0
    if not stable or gap >= 1e-12 or balance >= 1e-12:
        raise ValueError("reciprocal transition gate failed")
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    metrics, streams = {}, {}
    pooled = np.zeros((2, 4))
    count = 0
    for pid in sorted(base.TEST | base.VAL):
        actual, boundaries, p = base.ports(data[data[:, -1] == pid])
        inputs = np.c_[boundaries, p/s]
        reference = base.rollout(z0, inputs, actual[0])
        pred = base.rollout(z, inputs, actual[0])
        alt = base.rollout(series, inputs, actual[0])
        errors = np.asarray([reference[1:]-actual[1:], pred[1:]-actual[1:]])
        sq = np.sum(errors**2, axis=1)
        if pid in base.TEST:
            pooled += sq
            count += len(actual)-1
        metrics[str(pid)] = {"partition": "test" if pid in base.TEST else "validation",
                             "samples": len(actual), "rmse_C": np.sqrt(sq/(len(actual)-1)).tolist(),
                             "independent_max_C": float(np.max(abs(pred-alt)))}
        cols = "time_s " + " ".join(f"{n}_{suffix}_c" for suffix in
                                   ("measured", "unconstrained", "reciprocal")
                                   for n in base.NAMES)
        rows = np.c_[np.arange(len(actual))*base.DT, actual, reference, pred]
        streams[str(pid)] = archive_stream(root, "profile_"+str(pid), cols, rows.tolist(),
                                           "source 0.5s relative time; holdout initial state only")
    checks = {"train_disjoint": not bool(set(train_ids) & (base.TEST | base.VAL)),
              "positive_relative_capacity": bool(np.all(c > 0)),
              "reciprocity": balance < 1e-12,
              "positive_conductances": bool(np.all(g >= 0) and np.all(b >= 0)),
              "stable": bool(stable), "series": gap < 1e-12,
              "independent_rollout": max(m["independent_max_C"] for m in metrics.values()) < 1e-8}
    import scipy

    result = {"scope": "reciprocal four-state model vs independent unconstrained rates",
              "author_model": False, "full_hardware_acceptance": False,
              "source_doi": base.DATA_DOI, "source_sha256": base.DATA_SHA256,
              "source_license": "CC BY-SA 4.0", "node_order": base.NAMES,
              "baseline_entry_sha256": digest(base.__file__), "scipy": scipy.__version__,
              "source_archive_sha256":
                  "2553ea4d196d3ada62ec0e0492ed30bf949a07691296c50eacd01da167864435",
              "train_ids": train_ids, "validation_ids": sorted(base.VAL),
              "test_ids": sorted(base.TEST), "dt_s": base.DT,
              "baseline_reciprocity": reciprocity_audit(a0),
              "relative_c": c.tolist(), "relative_g": g.tolist(),
              "A": a.tolist(), "B_rates": b.tolist(), "baseline_A": a0.tolist(),
              "baseline_B_rates": b0.tolist(), "fit": fit, "baseline_training_sse": original_sse,
              "training_only_tighter_capacity_sensitivity": fit10 | {"relative_c": c10.tolist()},
              "absolute_capacity_identification": "blocked",
              "baseline_then_reciprocal": True, "metrics": metrics,
              "test_sample_weighted_rmse_C": np.sqrt(pooled/count).tolist(),
              "test_transitions": count, "checks": checks}
    (root/"result.json").write_text(json.dumps(result, indent=2))
    return publish(root, __file__, DOI, {}, streams, result,
                   ["Author checkpoint absent; not TNN reproduction.",
                    "C_PM=1 fixes gauge; unmeasured loss proxies, no SI calibration.",
                    "Fixed positive rates and 60s windows; not speed-varying TNN.",
                    "Capacity boundary sensitivity is not physical identification."], checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.dataset))
