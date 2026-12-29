"""Independent positive thermal-rate baseline, not author TNN reproduction."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from benchmarks.paper_replay_evidence import archive_stream, publish

DATA_SHA256 = "78f3d150f0f2ad9c5dc7ff24dd12c00d386ad530f48c1589ad24fcd88867d3ad"
DATA_DOI = "10.34740/KAGGLE/DSV/2161054"
DT = 0.5
NAMES = ("pm", "stator_yoke", "stator_tooth", "stator_winding")
BOUNDARY = ("ambient", "coolant")
FEATURES = ("current_sq", "speed_sq", "speed_abs", "electrical_abs", "constant")
HEADER = (
    "u_q", "coolant", "stator_winding", "u_d", "stator_tooth", "motor_speed",
    "i_d", "i_q", "pm", "stator_yoke", "ambient", "torque", "profile_id",
)
TEST = frozenset((60, 62, 74))
VAL = frozenset((4,))


def read_source(path):
    """Exact CSV identity; same immutable byte stream for verification and parse."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
        if digest.hexdigest() != DATA_SHA256:
            raise ValueError("TNN dataset byte identity mismatch")
        source.seek(0)
        if tuple(source.readline().decode().strip().split(",")) != HEADER:
            raise ValueError("unexpected dataset header")
        data = np.loadtxt(source, delimiter=",")
    if data.shape != (1_330_816, 13) or not np.isfinite(data).all():
        raise ValueError("unexpected dataset dimensions or nonfinite samples")
    ids = data[:, -1]
    if not np.all(ids == np.floor(ids)):
        raise ValueError("noninteger profile IDs")
    group_starts = np.r_[True, ids[1:] != ids[:-1]]
    if len(np.unique(ids)) != 69 or group_starts.sum() != 69:
        raise ValueError("unexpected profile blocks")
    if not (TEST | VAL) <= set(map(int, ids)):
        raise ValueError("held-out profiles missing")
    return data


def ports(data):
    """Temperatures, boundaries and nonnegative source proxies in native units."""
    ind = HEADER.index
    temp = data[:, [ind(n) for n in NAMES]]
    bound = data[:, [ind(n) for n in BOUNDARY]]
    speed = data[:, ind("motor_speed")]
    i_d, i_q = data[:, ind("i_d")], data[:, ind("i_q")]
    u_d, u_q = data[:, ind("u_d")], data[:, ind("u_q")]
    proxy = np.column_stack(
        (i_d**2 + i_q**2, speed**2, abs(speed),
         abs(1.5 * (i_d * u_d + i_q * u_q)), np.ones(len(data)))
    )
    return temp, bound, proxy


def train_only(data):
    ids = data[:, -1].astype(int)
    mask = ~np.isin(ids, tuple(TEST | VAL))
    training = data[mask]
    train_ids = sorted(set(map(int, ids[mask])))
    if set(train_ids) & (TEST | VAL):
        raise ValueError("held-out group in fitting subset")
    return training, train_ids


def fit(training):
    """Fixed 60-second left-hold integral windows; never takes holdout arguments."""
    from scipy.optimize import nnls

    ids = training[:, -1].astype(int)
    if set(ids) & (TEST | VAL):
        raise ValueError("holdout passed to fit")
    scales = ports(training)[2].max(axis=0)
    if np.any(scales <= 0):
        raise ValueError("unexcited feature")
    designs = [[] for _ in NAMES]
    targets = [[] for _ in NAMES]
    for pid in sorted(set(ids)):
        temp, boundary, x = ports(training[ids == pid])
        x /= scales
        n = (len(temp) - 1) // 120
        if not n:
            continue
        ends = np.arange(1, n + 1) * 120
        starts = ends - 120

        def avg(a, count=n):
            return a[:count * 120].reshape(count, 120, -1).mean(axis=1)

        for i in range(4):
            other = [j for j in range(4) if j != i]
            designs[i].append(np.c_[
                avg(temp[:, other] - temp[:, i, None]),
                avg(boundary - temp[:, i, None]), avg(x)
            ])
            targets[i].append((temp[ends, i] - temp[starts, i]) / (120 * DT))
    a, b = np.zeros((4, 4)), np.zeros((4, 7))
    metrics = []
    for i in range(4):
        design = np.vstack(designs[i])
        y = np.concatenate(targets[i])
        norm = np.linalg.norm(design, axis=0)
        if np.any(norm <= 0):
            raise ValueError("unexcited rate parameter column")
        coef_scaled, _ = nnls(design / norm, y)
        c = coef_scaled / norm
        other = [j for j in range(4) if j != i]
        a[i, other] = c[:3]
        a[i, i] = -sum(c[:5])
        b[i] = c[3:]
        metrics.append({
            "node": NAMES[i], "windows": len(y),
            "normalized_condition": float(np.linalg.cond(design / norm)),
            "rmse_K_per_s": float(np.sqrt(np.mean((design @ c - y)**2))),
            "rates": c.tolist(),
        })
    return a, b, scales, metrics


def transition(a, b):
    """Exact held-input transform and an independent 40-term matrix series."""
    from scipy.linalg import expm

    m = np.zeros((11, 11))
    m[:4, :4], m[:4, 4:] = a, b
    z = expm(m * DT)
    series = np.eye(11)
    term = np.eye(11)
    for k in range(1, 41):
        term = term @ (m * DT) / k
        series += term
    return z, series, float(np.max(abs(z - series)))


def rollout(z, inputs, initial):
    """No teacher forcing: initial measured temperature is the only target input."""
    state = np.empty((len(inputs), 4))
    state[0] = initial
    for k in range(len(inputs) - 1):
        state[k + 1] = z[:4, :4] @ state[k] + z[:4, 4:] @ inputs[k]
    return state


def run(root, dataset):
    data = read_source(dataset)
    training, train_ids = train_only(data)
    if len(training) != 1_233_488 or len(train_ids) != 65:
        raise ValueError("unexpected training subset")
    a, b, scales, fit_metrics = fit(training)
    del training
    eigenvalues = np.linalg.eigvals(a)
    z, series, discrepancy = transition(a, b)
    if max(eigenvalues.real) >= 0 or discrepancy >= 1e-12:
        raise ValueError("unstable or independently inconsistent thermal model")
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    streams, metrics = {}, {}
    for pid in sorted(TEST | VAL):
        actual, bounded, proxy = ports(data[data[:, -1] == pid])
        inputs = np.c_[bounded, proxy / scales]
        pred = rollout(z, inputs, actual[0])
        alt = rollout(series, inputs, actual[0])
        err = pred[1:] - actual[1:]
        persistence = actual[0] - actual[1:]
        metrics[str(pid)] = {
            "partition": "validation" if pid in VAL else "test",
            "samples": len(actual),
            "rmse_C": np.sqrt(np.mean(err**2, axis=0)).tolist(),
            "mae_C": np.mean(abs(err), axis=0).tolist(),
            "max_abs_C": np.max(abs(err), axis=0).tolist(),
            "end_error_C": (pred[-1] - actual[-1]).tolist(),
            "initial_persistence_rmse_C": np.sqrt(np.mean(persistence**2, axis=0)).tolist(),
            "exact_series_max_C": float(np.max(abs(alt - pred))),
        }
        cols = (
            "time_s " + " ".join(n + "_reference_c" for n in NAMES) + " "
            + " ".join(n + "_estimated_c" for n in NAMES)
        )
        rows = np.c_[np.arange(len(actual)) * DT, actual, pred]
        streams[str(pid)] = archive_stream(
            root, "profile_" + str(pid), cols, rows.tolist(),
            "0.5 s profile-relative temperature; initial measured state only; "
            "previous input left hold",
        )
    checks = {
        "train_disjoint": not bool(set(train_ids) & (TEST | VAL)),
        "positive_off_diagonal": bool(np.all(a - np.diag(np.diag(a)) >= 0)),
        "positive_inputs": bool(np.all(b >= 0)),
        "stable": bool(max(eigenvalues.real) < 0),
        "independent_transition": discrepancy < 1e-12,
        "independent_rollout": max(r["exact_series_max_C"] for r in metrics.values()) < 1e-8,
    }
    scope = (
        "Independent fitted positive four-state thermal-rate model on author data; "
        "not author TNN or calibrated reciprocal SI LPTN"
    )
    result = {
        "scope": scope, "dataset_sha256": DATA_SHA256, "dataset_doi": DATA_DOI,
        "dt": DT, "train_ids": train_ids, "train_rows": 1_233_488,
        "val_ids": sorted(VAL), "test_ids": sorted(TEST), "node_order": NAMES,
        "boundary_order": BOUNDARY, "feature_order": FEATURES,
        "train_only_scales": scales.tolist(), "A_rates_per_s": a.tolist(),
        "B": b.tolist(), "eig_real_per_s": eigenvalues.real.tolist(), "fit": fit_metrics,
        "metrics": metrics, "exact_discretization_series_max": discrepancy, "checks": checks,
    }
    (root / "result.json").write_text(json.dumps(result, indent=2))
    return publish(
        root, __file__, "10.1016/j.engappai.2022.105537", {}, streams,
        result,
        [
            "Author TNN weights absent; independent fit only.",
            "Rate matrix not reciprocal physical conductance calibration.",
            "Profile-relative time and left hold are benchmark assumptions.",
        ],
        checks,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.dataset))
