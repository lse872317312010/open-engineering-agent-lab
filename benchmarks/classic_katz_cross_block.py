"""Katz raw author chronological held-out support, independent from author lookup."""

import argparse
import json
from pathlib import Path

import numpy as np

from benchmarks.classic_katz_measured_thermal import (
    AMBIENT,
    AUTHOR_COMMIT,
    AUTHOR_TREE,
    CTH,
    RTH,
    SOURCE_PDF_SHA256,
    contiguous,
    map_rows,
    thermal,
    verify_author,
)


def collapse(raw, map_valid, mapped):
    t, starts, counts = np.unique(raw[:, 0], return_index=True, return_counts=True)
    torque, speed, bus, amps = raw[:, 1:5].T
    pin = bus * amps
    shaft = torque * speed
    # Timestamp means of measured products, not product of timestamp mean channels.
    features = np.column_stack((torque, speed, bus, raw[:, 5], pin, shaft, pin - shaft))
    values = np.add.reduceat(features, starts, axis=0) / counts[:, None]
    valid = np.add.reduceat(map_valid.astype(int), starts) == counts
    map_mean = np.add.reduceat(mapped, starts, axis=0) / counts[:, None]
    map_mean[~valid] = np.nan
    return t, values, map_mean, valid


def error(pred, truth):
    e = pred - truth
    return dict(
        count=len(e),
        bias_W=float(np.mean(e)),
        mae_W=float(np.mean(abs(e))),
        rms_W=float(np.sqrt(np.mean(e**2))),
        abs_p95_W=float(np.quantile(abs(e), 0.95)),
    )


def compare(train, held, scale):
    from scipy.spatial import cKDTree

    t, x, _, _ = train
    h, y, author, valid = held
    cols = len(scale)
    tx = x[:, :cols] / scale
    hy = y[:, :cols] / scale
    dist, idx = cKDTree(tx).query(hy, k=5, distance_upper_bound=1.0)
    supported = np.sum(np.isfinite(dist), axis=1) >= 3
    ids = np.flatnonzero(supported)
    if len(ids) == 0:
        return dict(supported=0, total=len(h), scale=scale)
    near = idx[ids]
    d = dist[ids]
    # Never use a training sentinel row or query-side power during fit.
    safe = np.where(np.isfinite(d), near, 0)
    data = x[safe, 4:7].copy()
    data[~np.isfinite(d)] = np.nan
    pred = np.nanmedian(data, axis=1)
    actual = y[ids, 4:7]
    # Shape-independent brute-force distance checks for 25 selected queries.
    checks = 0
    reference_error = 0.0
    for j in np.linspace(0, len(ids) - 1, min(25, len(ids)), dtype=int):
        exact = np.sort(np.linalg.norm(tx - hy[ids[j]], axis=1))[:5]
        finite = np.isfinite(d[j])
        reference_error = max(reference_error, float(np.max(abs(exact[finite] - d[j, finite]))))
        checks += 1
    both = valid[ids]
    stats = dict(
        total=len(h),
        supported=len(ids),
        scale=scale,
        supported_abs_torque_p95_Nm=float(np.quantile(abs(y[ids, 0]), 0.95)),
        supported_abs_torque_max_Nm=float(np.max(abs(y[ids, 0]))),
        training_unique_used=len(np.unique(near[np.isfinite(d)])),
        nearest_normalized_distance_median=float(np.median(d[:, 0])),
        nearest_bus_abs_delta_median_V=float(np.median(abs(y[ids, 2] - x[near[:, 0], 2]))),
        held_flag_mixed_count=int(np.count_nonzero((y[ids, 3] > 0) & (y[ids, 3] < 1))),
        held_negative_shaft_share=float(np.mean(actual[:, 1] < 0)),
        held_negative_net_share=float(np.mean(actual[:, 2] < 0)),
        net_proxy=error(pred[:, 2], actual[:, 2]),
        input_power=error(pred[:, 0], actual[:, 0]),
        input_power_via_net_proxy=error(pred[:, 2] + actual[:, 1], actual[:, 0]),
        author_lookup_common_subset_count=int(np.sum(both)),
        train_only_on_author_subset=error(pred[both, 0], actual[both, 0]) if np.any(both) else None,
        author_lookup_on_same_subset=error(author[ids[both], 0], actual[both, 0])
        if np.any(both)
        else None,
        independent_neighbor_distance_checks=checks,
        independent_distance_max=reference_error,
    )
    # All held timestamp intervals must be contiguous in original block and supported.
    guess = np.full(len(h), np.nan)
    guess[ids] = pred[:, 2]
    segments = contiguous(supported)
    reports = []
    for a, b in segments:
        g = thermal(h[a:b], guess[a:b])
        raw = thermal(h[a:b], y[a:b, 6])
        reports.append((g, raw))
    stats["thermal_segments"] = len(reports)
    stats["native_thermal_intervals"] = sum(a["intervals"] + b["intervals"] for a, b in reports)
    stats["matched_duration_s"] = sum(a["duration_s"] for a, b in reports)
    stats["held_total_duration_s"] = float(h[-1] - h[0])
    if reports:
        stats["predicted_net_energy_J"] = sum(a["input_energy_j"] for a, b in reports)
        stats["actual_net_proxy_energy_J"] = sum(b["input_energy_j"] for a, b in reports)
        stats["max_native_exact_K"] = max(v["native_exact_max_k"] for rec in reports for v in rec)
        longest = max(reports, key=lambda v: v[0]["duration_s"])
        stats["longest_segment"] = dict(predicted=longest[0], actual_proxy=longest[1])
    return stats


def run(repo):
    pins = verify_author(Path(repo))
    from scipy.io import loadmat

    raw = np.loadtxt(Path(repo) / "ex8_emap_raw.csv", delimiter=",")
    if raw.shape != (67320, 6):
        raise ValueError("source shape differs")
    split = np.flatnonzero(np.diff(raw[:, 0]) < 0) + 1
    if split.tolist() != [33588]:
        raise ValueError("source time reset differs")
    v, m, err = map_rows(raw, loadmat(Path(repo) / "lookup.mat"))
    a = collapse(raw[: split[0]], v[: split[0]], m[: split[0]])
    b = collapse(raw[split[0] :], v[split[0] :], m[split[0] :])
    rows = []
    for train, held, number in ((a, b, 2), (b, a, 1)):
        for scales in ([0.1, 5.0], [0.02, 1.0], [0.02, 1.0, 0.5]):
            rows.append(dict(held_block=number, **compare(train, held, scales)))
    return dict(
        author_source_pins=pins,
        author_commit=AUTHOR_COMMIT,
        author_tree=AUTHOR_TREE,
        historical_thesis_pdf_sha256=SOURCE_PDF_SHA256,
        thermal_source_parameters=dict(ambient_C=AMBIENT, R_K_W=RTH, C_J_K=CTH),
        raw_rows=len(raw),
        reset_row_1indexed=33589,
        historical_thesis_pdf_supplied_this_run=False,
        independent_map_interpolation_max_W=err,
        rows=rows,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--author-repo", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    Path(a.out).write_text(
        json.dumps(run(a.author_repo), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
