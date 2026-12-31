"""Marchal real author log timing, interpolation and offline smoothing scope."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks import frontier_marchal_load_torque as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = "elastic_actuation_arm/calibration/optimisation/analysis/sim2real.py"
ANALYSIS_SHA = "a3504fb089380654e9122bed69408537adefbfee838c1c0e8e207f19f0b3a2e7"
ANALYSIS_BLOB = "fcafdd1c0722cacc5ad885e36ccb157363951430"
PINS = {
    "benchmarks/frontier_marchal_load_torque.py": (
        "3c13162abaa8f142cdd1ac9f029d8fee777afa634f48f4268bed9a5b59205f95"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "benchmarks/frontier_qu_double_position.py": (
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
}
DT = 0.006
WINDOW = int(3 // DT)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def assets(root):
    root = Path(root).absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError("canonical author source root required")
    a = prior.verified_assets(root)
    p = root / ANALYSIS
    if p.resolve() != p or not p.is_file() or p.stat().st_size > 100000:
        raise ValueError("missing or linked Marchal analysis source")
    raw = p.read_bytes()
    if (
        sha(raw) != ANALYSIS_SHA
        or hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() != ANALYSIS_BLOB
    ):
        raise ValueError("Marchal analysis source differs")
    for name, digest in PINS.items():
        f = ROOT / name
        if f.resolve() != f or not f.is_file() or sha(f.read_bytes()) != digest:
            raise ValueError("Marchal native dependency differs")
    return a


def guard_clock(t):
    if t.ndim != 1 or len(t) < 2 or not np.isfinite(t).all() or not np.all(np.diff(t) > 0):
        raise ValueError("strict finite increasing clock required")


def paired_nearest(ts, queries):
    """Adapted exact author walking selector: summed L1, forward and later on tie."""
    if ts.ndim != 2 or ts.shape[1] != 2:
        raise ValueError("two joint clocks required")
    guard_clock(ts[:, 0])
    guard_clock(ts[:, 1])
    guard_clock(queries)
    idx = 0
    out = []
    for q in queries:
        while idx + 1 < len(ts):
            cur = abs(q - ts[idx, 0]) + abs(q - ts[idx, 1])
            nxt = abs(q - ts[idx + 1, 0]) + abs(q - ts[idx + 1, 1])
            if nxt > cur:
                break
            idx += 1
        out.append(idx)
    return np.array(out, dtype=int)


def full_nearest(ts, queries):
    """Independent bounded batches exhaustive across all recorded pairs, later exact tie."""
    out = []
    ties = 0
    for a in range(0, len(queries), 64):
        q = queries[a : a + 64, None]
        cost = abs(q - ts[None, :, 0]) + abs(q - ts[None, :, 1])
        mincost = cost.min(axis=1)
        out.extend(len(ts) - 1 - np.argmin(cost[:, ::-1], axis=1))
        ties += int(np.count_nonzero(np.sum(cost == mincost[:, None], axis=1) > 1))
    return np.array(out), ties


def nearest1(t, q):
    i = np.clip(np.searchsorted(t, q), 1, len(t) - 1)
    return np.where(abs(q - t[i]) <= abs(q - t[i - 1]), i, i - 1)


def gradient_reference(v, t):
    guard_clock(t)
    if v.shape != t.shape or not np.isfinite(v).all():
        raise ValueError("matching finite derivative port required")
    d = np.empty_like(v)
    h0 = t[1:-1] - t[:-2]
    h1 = t[2:] - t[1:-1]
    d[1:-1] = (
        -h1 / (h0 * (h0 + h1)) * v[:-2]
        + (h1 - h0) / (h0 * h1) * v[1:-1]
        + h0 / (h1 * (h0 + h1)) * v[2:]
    )
    d[0] = (v[1] - v[0]) / (t[1] - t[0])
    d[-1] = (v[-1] - v[-2]) / (t[-1] - t[-2])
    return d


def savgol_reference(y, window=WINDOW):
    """Independent scaled polynomial least-squares convolution plus edge fits."""
    if window < 5 or window % 2 != 1 or len(y) < window or not np.isfinite(y).all():
        raise ValueError("odd full polynomial window required")
    h = window // 2
    x = np.arange(-h, h + 1) / h
    matrix = np.polynomial.polynomial.polyvander(x, 3)
    inv = np.linalg.pinv(matrix)
    middle = np.convolve(y, inv[0], mode="valid")
    left = matrix[:h] @ (inv @ y[:window])
    right = matrix[-h:] @ (inv @ y[-window:])
    return np.concatenate([left, middle, right])


def interpolate(t, y, q):
    from scipy.interpolate import CubicSpline, interp1d

    guard_clock(t)
    if q.min() < t[0] or q.max() > t[-1] or y.shape != t.shape:
        raise ValueError("no alignment extrapolation")
    source = interp1d(t, y, kind="cubic", bounds_error=True)(q)
    independent = CubicSpline(t, y, bc_type="not-a-knot", extrapolate=False)(q)
    return source, float(np.max(abs(source - independent)))


def native_load(model, joint, torque, v, a):
    vals = np.array(
        [
            prior.native(model, joint, float(x), float(y), float(z), math.tanh(20 * float(y)))
            for x, y, z in zip(torque, v, a, strict=True)
        ]
    )
    ref = prior.reference(joint, torque, v, a)
    err = float(np.max(abs(vals - ref)))
    if err > 1e-10:
        raise ValueError("native load reference differs")
    return vals, err


def metric(x):
    return dict(rms=float(np.sqrt(np.mean(x * x))), peak=float(np.max(abs(x))))


def smoothing(t, torque, v, a):
    """Literal source SavGol and recomputed nonuniform acceleration; offline only."""
    from scipy.signal import savgol_filter

    def filt(x):
        y = savgol_filter(x, WINDOW, 3, mode="interp")
        ref = savgol_reference(x)
        return y, float(np.max(abs(y - ref)))

    tq, et = filt(torque)
    vv, ev = filt(v)
    grad = np.gradient(vv, t)
    grad_error = float(np.max(abs(grad - gradient_reference(vv, t))))
    aa, ea = filt(grad)
    wrong, ew = filt(np.gradient(vv, DT))
    if max(et, ev, ea, ew, grad_error) > 1e-8:
        raise ValueError("independent offline polynomial/gradient reference differs")
    h = WINDOW // 2
    future = t[2 * h :] - t[h:-h]
    span = t[WINDOW - 1 :] - t[: len(t) - WINDOW + 1]
    return (
        tq,
        vv,
        aa,
        wrong,
        dict(
            torque_filter_reference_Nm=et,
            velocity_filter_reference_rad_s=ev,
            acceleration_filter_reference_rad_s2=ea,
            wrong_dt_filter_reference_rad_s2=ew,
            nonuniform_gradient_reference_rad_s2=grad_error,
            window_span_s=[float(span.min()), float(span.max())],
            centered_future_span_s=[float(future.min()), float(future.max())],
            smoothed_minus_raw_torque_Nm=metric(tq - torque),
            smoothed_minus_raw_velocity_rad_s=metric(vv - v),
            recomputed_minus_logged_acceleration_rad_s2=metric(aa - a),
            uniform_dt_minus_nonuniform_acceleration_rad_s2=metric(wrong - aa),
        ),
    )


def report(source):
    import scipy

    data = assets(source)
    model, _ = prior.model()
    outputs = []
    total_rows = 0
    native_count = 0
    cubic_max = dict(torque_Nm=0.0, velocity_rad_s=0.0, acceleration_rad_s2=0.0)
    for exp in prior.EXPS:
        raw = [prior.load(data[prior.DATA + f"data_file_{j}_Exp{exp}.txt"]) for j in (2, 3)]
        absolute = np.column_stack([a[:, 0] for a in raw])
        if len(raw[0]) != len(raw[1]):
            raise ValueError("source pair count differs")
        t0 = float(max(absolute[0]))
        ts = absolute - t0
        q = np.arange(int(math.floor(float(min(ts[-1])) / DT)) + 1, dtype=float) * DT
        if q[-1] > min(ts[-1]):
            raise ValueError("overlap grid exceeded source")
        idx = paired_nearest(ts, q)
        oracle, ties = full_nearest(ts, q)
        if not np.array_equal(idx, oracle):
            raise ValueError("author L1 walking/independent exhaustive differs")
        per = []
        for j, a in zip((2, 3), raw, strict=True):
            clock = ts[:, j - 2]
            v = a[:, 2] / 180 * np.pi
            acc = a[:, 3] / 180 * np.pi
            tau = a[:, 5]
            rawload, err = native_load(model, j, tau, v, acc)
            c0, e0 = interpolate(clock, rawload, q)
            tt, e1 = interpolate(clock, tau, q)
            vv, e2 = interpolate(clock, v, q)
            aa, e3 = interpolate(clock, acc, q)
            aligned, err2 = native_load(model, j, tt, vv, aa)
            late = nearest1(clock, q)
            tq, sv, sa, wa, sm = smoothing(absolute[:, j - 2], tau, v, acc)
            smooth, err3 = native_load(model, j, tq, sv, sa)
            wrong_gradient = prior.reference(j, tq, sv, wa)
            smooth_aligned, e4 = interpolate(clock, smooth, q)
            wrong_clock, e5 = interpolate(ts[:, 0], rawload, q)
            event_age = q - clock[idx]
            # Source analysis trims simulated times 5<t<55, actual sim clock absent.
            # Apply same numerical interval to explicitly declared overlap grid,
            # both source absolute timestamp and relative origin alternatives.
            mask_abs = (q + t0 > 5) & (q + t0 < 55)
            mask_rel = (q > 5) & (q < 55)
            per_cubic = dict(
                torque_Nm=max(e0, e1, e4, e5), velocity_rad_s=e2, acceleration_rad_s2=e3
            )
            if max(per_cubic.values()) > 1e-10:
                raise ValueError("independent cubic reference differs")
            for k, vv0 in per_cubic.items():
                cubic_max[k] = max(cubic_max[k], vv0)
            per.append(
                dict(
                    joint=j,
                    rows=len(a),
                    grid_count=len(q),
                    paired_future=int(np.sum(event_age < 0)),
                    paired_age_s=[float(event_age.min()), float(event_age.max())],
                    paired_diff_independent_nearest_count=int(np.sum(idx != late)),
                    rawload_nearest_pair_minus_cubic_Nm=metric(rawload[idx] - c0),
                    independent_nearest_minus_cubic_Nm=metric(rawload[late] - c0),
                    nonlinear_interpolation_order_difference_Nm=metric(aligned - c0),
                    wrong_common_clock_difference_Nm=metric(wrong_clock - c0),
                    raw_vs_offline_smoothed_load_Nm=metric(smooth - rawload),
                    wrong_uniform_dt_load_Nm=metric(wrong_gradient - smooth),
                    smooth_vs_raw_cubic_absolute_window_Nm=metric((smooth_aligned - c0)[mask_abs]),
                    smooth_vs_raw_cubic_relative_window_Nm=metric((smooth_aligned - c0)[mask_rel]),
                    independent_native_max_Nm=max(err, err2, err3),
                    independent_cubic_max_by_port=per_cubic,
                    smoothing=sm,
                )
            )
            total_rows += len(a)
            native_count += 2 * len(a) + len(q)
        outputs.append(
            dict(
                experiment=exp,
                t0_absolute_s=t0,
                relative_start_s=list(ts[0]),
                relative_end_s=list(ts[-1]),
                grid_count=len(q),
                grid_first_s=float(q[0]),
                grid_last_s=float(q[-1]),
                paired_source_skew_max_s=float(np.max(abs(ts[:, 0] - ts[:, 1]))),
                exhaustive_L1_exact_tie_count=ties,
                absolute_window_count=int(np.sum(mask_abs)),
                relative_window_count=int(np.sum(mask_rel)),
                absolute_relative_window_membership_difference=int(np.sum(mask_abs != mask_rel)),
                per_joint=per,
            )
        )
    rows = [r for e in outputs for r in e["per_joint"]]
    metrics = (
        "rawload_nearest_pair_minus_cubic_Nm",
        "nonlinear_interpolation_order_difference_Nm",
        "wrong_common_clock_difference_Nm",
        "raw_vs_offline_smoothed_load_Nm",
        "wrong_uniform_dt_load_Nm",
        "smooth_vs_raw_cubic_absolute_window_Nm",
    )
    summary = dict(
        paired_L1_exact_tie_queries=sum(e["exhaustive_L1_exact_tie_count"] for e in outputs),
        paired_joint_query_count=sum(r["grid_count"] for r in rows),
        paired_future_joint_queries=sum(r["paired_future"] for r in rows),
        paired_vs_individual_nearest_different=sum(
            r["paired_diff_independent_nearest_count"] for r in rows
        ),
        paired_age_range_s=[
            min(r["paired_age_s"][0] for r in rows),
            max(r["paired_age_s"][1] for r in rows),
        ],
        absolute_relative_window_membership_difference=sum(
            e["absolute_relative_window_membership_difference"] for e in outputs
        ),
        offline_window_span_s=[
            min(r["smoothing"]["window_span_s"][0] for r in rows),
            max(r["smoothing"]["window_span_s"][1] for r in rows),
        ],
        offline_future_half_span_s=[
            min(r["smoothing"]["centered_future_span_s"][0] for r in rows),
            max(r["smoothing"]["centered_future_span_s"][1] for r in rows),
        ],
        max_by_metric={
            k: dict(
                peak=max(r[k]["peak"] for r in rows),
                max_single_joint_file_rms=max(r[k]["rms"] for r in rows),
            )
            for k in metrics
        },
        native_reference_max_Nm=max(r["independent_native_max_Nm"] for r in rows),
    )
    return dict(
        doi=prior.DOI,
        author_commit=prior.COMMIT,
        source_asset_hashes={**prior.PINS, **prior.DATA_PINS, ANALYSIS: ANALYSIS_SHA},
        analysis_git_blob=ANALYSIS_BLOB,
        code_dependencies=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        runtime=dict(numpy=np.__version__, scipy=scipy.__version__),
        source_experiments=len(outputs),
        source_raw_rows=total_rows,
        common_overlap_grid_s=DT,
        paired_grid_count=sum(x["grid_count"] for x in outputs),
        native_load_evaluations=native_count,
        independent_cubic_max_by_port=cubic_max,
        summary=summary,
        offline_savgol_window_samples=WINDOW,
        offline_savgol_polynomial_order=3,
        experiments=outputs,
        source_measured_load_torque_rows=0,
        source_simulation_rows=0,
        source_analysis_wrapper_verified=False,
        data_license_unconfirmed=True,
        scope="Actual author raw actuator/kinematic logs; calibration parser common t0 and paired "
        "nearest L1 vs declared 6ms overlap grid and independent joint cubic interpolation. "
        "The analysis script offline SavGol 499 samples and nonuniform gradient (raw clock) are "
        "separate from raw calibration parser. Known pinned load-torque function applied "
        "conditionally (analysis add_load_torque wrapper unavailable); no simulation logs or "
        "actual author alignment queries. 5<t<55 source simulation trim applied only to declared "
        "analysis grids, relative/absolute alternatives. Differences are processing sensitivity, "
        "not measured load/NRMSE/error or causal online filter. No original traces redistributed.",
        execution_trust_scope="Trusted clean pinned checkout, no concurrent source mutation.",
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(source, out, *, verify_only=False):
    root = Path(source).absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError("canonical source root required")
    with output_directory(out) as (p, fd):
        if p.is_relative_to(root):
            raise ValueError("output outside private source root required")
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            if (
                existing is None
                or not stat.S_ISREG(existing.st_mode)
                or existing.st_size > 1024 * 1024
            ):
                raise ValueError("verify-only requires bounded regular existing result")
        elif existing is not None:
            raise FileExistsError("output exists")
        raw = (json.dumps(report(root), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(p, fd)
        if verify_only:
            rfd = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(rfd, "rb") as stream:
                st = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(st.st_mode)
                    or st.st_size != len(raw)
                    or (st.st_ino, st.st_dev) != (existing.st_ino, existing.st_dev)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("result replay differs")
            _same_parent(p, fd)
            return
        tmp = ".marchal-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                if stream.write(raw) != len(raw):
                    raise OSError("short write")
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.source_root, a.output, verify_only=a.verify_only)


if __name__ == "__main__":
    main()
