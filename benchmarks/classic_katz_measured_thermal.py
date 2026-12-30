"""Katz original dynamometer time records: conditional thermal replay, not measured temperature."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_katz_author_data import (
    AUTHOR_COMMIT,
    AUTHOR_TREE,
    SOURCE_PDF_SHA256,
    SOURCE_PINS,
    git_bytes,
    git_object_sha1,
    git_text,
    require_hash,
)
from oeal.multiphysics import rk4

README_SHA = "68ef72e5f8b9cd35ec98f2f4a56822b516bb3475dcdd56b57b91c339a2bf5cfd"
RTH, CTH, AMBIENT = 1.23, 32.0, 25.0
TAU = RTH * CTH


def verify_author(repo):
    """Exact author committed objects and local bytes; never execute author MATLAB."""
    if (
        repo.is_symlink()
        or not repo.is_dir()
        or repo.resolve() != Path(git_text(repo, "rev-parse", "--show-toplevel")).resolve()
    ):
        raise ValueError("author checkout identity differs")
    if (
        git_text(repo, "rev-parse", "HEAD") != AUTHOR_COMMIT
        or git_text(repo, "rev-parse", "HEAD^{tree}") != AUTHOR_TREE
    ):
        raise ValueError("author commit/tree differs")
    if (
        git_text(repo, "for-each-ref", "refs/replace")
        or (repo / git_text(repo, "rev-parse", "--git-path", "info/grafts")).exists()
    ):
        raise ValueError("author replaced/grafted objects forbidden")
    for kind, ref, pin in (("commit", "HEAD", AUTHOR_COMMIT), ("tree", "HEAD^{tree}", AUTHOR_TREE)):
        if git_object_sha1(kind, git_bytes(repo, "cat-file", kind, ref)) != pin:
            raise ValueError("author commit/tree object bytes differ")
    pins = dict(SOURCE_PINS, **{"README.txt": README_SHA})
    for name, expected in pins.items():
        ref = f"HEAD:{name}"
        blob = git_bytes(repo, "show", "--no-ext-diff", "--no-textconv", ref)
        if hashlib.sha256(blob).hexdigest() != expected or git_object_sha1(
            "blob", blob
        ) != git_text(repo, "rev-parse", ref):
            raise ValueError(f"author committed blob differs: {name}")
        require_hash(repo / name, expected)
    return pins


def map_rows(raw, lookup):
    from scipy.interpolate import RegularGridInterpolator

    t = lookup["t_grid"][:, 0]
    s = lookup["s_grid"][0]
    vals = np.stack([lookup["pe_grid"], lookup["loss_grid"]], axis=-1)
    if vals.shape != (100, 100, 2) or not np.all(np.diff(t) > 0) or not np.all(np.diff(s) > 0):
        raise ValueError("invalid source map axes")
    xy = raw[:, 1:3]
    valid = (xy[:, 0] >= t[0]) & (xy[:, 0] <= t[-1]) & (xy[:, 1] >= s[0]) & (xy[:, 1] <= s[-1])
    q = xy[valid]
    i = np.clip(np.searchsorted(t, q[:, 0], side="right") - 1, 0, 98)
    j = np.clip(np.searchsorted(s, q[:, 1], side="right") - 1, 0, 98)
    u = (q[:, 0] - t[i]) / (t[i + 1] - t[i])
    v = (q[:, 1] - s[j]) / (s[j + 1] - s[j])
    direct = (
        (1 - u[:, None]) * (1 - v[:, None]) * vals[i, j]
        + u[:, None] * (1 - v[:, None]) * vals[i + 1, j]
        + (1 - u[:, None]) * v[:, None] * vals[i, j + 1]
        + u[:, None] * v[:, None] * vals[i + 1, j + 1]
    )
    ref = RegularGridInterpolator((t, s), vals, bounds_error=True)(q)
    result = np.full((len(raw), 2), np.nan)
    result[valid] = direct
    return valid, result, float(np.max(np.abs(direct - ref)))


def group(block, valid, map_values, method):
    """Group equal recorded timestamps; never invent sub-timestamp intervals."""
    times, starts, counts = np.unique(block[:, 0], return_index=True, return_counts=True)
    pin = block[:, 3] * block[:, 4]
    shaft = block[:, 1] * block[:, 2]
    raw = np.column_stack([pin, shaft, pin - shaft, map_values])
    all_valid = np.add.reduceat(valid.astype(int), starts) == counts
    if method == "mean":
        data = np.add.reduceat(raw, starts, axis=0) / counts[:, None]
    else:
        data = raw[starts + counts - 1].copy()
    # No map inference if any original row at that timestamp was out of domain.
    data[~all_valid, 3:] = np.nan
    return times, data, all_valid, counts


def thermal(t, p):
    """Native RK4 with actual elapsed interval and linearly interpolated power."""
    if len(t) < 2 or not np.all(np.diff(t) > 0) or not np.isfinite(p).all():
        raise ValueError("thermal trace needs finite positive intervals")
    theta = np.zeros(3)  # temperature rise, input energy, heat rejected
    exact = 0.0
    max_error = balance = 0.0
    peak = low = 0.0
    for i, h in enumerate(np.diff(t)):
        p0, p1 = p[i : i + 2]
        slope = (p1 - p0) / h

        def rhs(u, x, p0=p0, slope=slope):
            power = p0 + slope * u
            return np.array([(power - x[0] / RTH) / CTH, power, x[0] / RTH])

        theta = rk4(rhs, 0.0, theta, float(h))
        psi = -math.expm1(-h / TAU)
        exact = exact * math.exp(-h / TAU) + RTH * (p0 * psi + slope * (h - TAU * psi))
        max_error = max(max_error, abs(theta[0] - exact))
        balance = max(balance, abs(CTH * theta[0] + theta[2] - theta[1]))
        peak = max(peak, float(theta[0]))
        low = min(low, float(theta[0]))
    return dict(
        intervals=len(t) - 1,
        duration_s=float(t[-1] - t[0]),
        input_energy_j=float(theta[1]),
        rejected_heat_j=float(theta[2]),
        final_temperature_c=float(theta[0] + AMBIENT),
        peak_temperature_c=peak + AMBIENT,
        min_temperature_c=low + AMBIENT,
        native_exact_max_k=max_error,
        energy_balance_max_j=balance,
    )


def author_filter(t, p):
    """Author get_motor_performance.m even-grid filter, rederived not executed."""
    tt = np.linspace(t[0], t[-1], len(t))
    power = np.interp(tt, t, p)
    dt = tt[1] - tt[0]
    theta = 0.0
    peak = 0.0
    for value in power:
        theta = (1 - dt / TAU) * theta + dt / CTH * value
        peak = max(peak, float(theta))
    return dict(
        final_temperature_c=float(theta + AMBIENT),
        peak_temperature_c=peak + AMBIENT,
        even_dt_s=float(dt),
        filter_updates=len(power),
    )


def summarize_segment(t, data):
    raw = data[:, 2]
    mapped = data[:, 4]
    # Author loss grid distinct from electrical input minus shaft; retain both.
    raw_signed = thermal(t, raw)
    raw_clipped = thermal(t, np.maximum(raw, 0.0))
    map_loss = thermal(t, mapped)
    map_difference = thermal(t, data[:, 3] - data[:, 1])
    return dict(
        raw_signed=raw_signed,
        raw_nonnegative=raw_clipped,
        map_loss=map_loss,
        map_input_minus_shaft=map_difference,
        author_even_filter=author_filter(t, mapped),
        negative_raw_group_count=int(np.count_nonzero(raw < 0)),
    )


def contiguous(valid):
    edges = np.diff(np.r_[False, valid, False].astype(int))
    return [
        (int(a), int(b))
        for a, b in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1), strict=True)
        if b - a >= 2
    ]


def run(repo, source_pdf=None):

    pins = verify_author(Path(repo))
    if source_pdf is not None:
        require_hash(Path(source_pdf), SOURCE_PDF_SHA256)
    from scipy.io import loadmat

    raw = np.loadtxt(Path(repo) / "ex8_emap_raw.csv", delimiter=",")
    if raw.shape != (67320, 6):
        raise ValueError("source raw row count differs")
    split = np.flatnonzero(np.diff(raw[:, 0]) < 0) + 1
    if split.tolist() != [33588]:
        raise ValueError("source reset identity differs")
    lookup = loadmat(Path(repo) / "lookup.mat")
    valid, values, interp_error = map_rows(raw, lookup)
    rows = []
    for i, (a, b) in enumerate(((0, 33588), (33588, len(raw)))):
        block = raw[a:b]
        for method in ("mean", "last"):
            t, data, ok, counts = group(block, valid[a:b], values[a:b], method)
            signed = thermal(t, data[:, 2])
            clipped = thermal(t, np.maximum(data[:, 2], 0.0))
            runs = contiguous(ok)
            longest = max(runs, key=lambda pair: t[pair[1] - 1] - t[pair[0]])
            intervals = sum(j - k - 1 for k, j in runs)
            segments = []
            for k, j in runs:
                segments.append(summarize_segment(t[k:j], data[k:j]))
            # Do not carry artificial initial temperature over out-of-domain gaps.
            scope_energy = {
                key: sum(s[key]["input_energy_j"] for s in segments)
                for key in ("raw_signed", "raw_nonnegative", "map_loss", "map_input_minus_shaft")
            }
            longest_result = segments[runs.index(longest)]
            kinds = ("raw_signed", "raw_nonnegative", "map_loss", "map_input_minus_shaft")
            native_max = max(s[key]["native_exact_max_k"] for s in segments for key in kinds)
            energy_max = max(s[key]["energy_balance_max_j"] for s in segments for key in kinds)
            rows.append(
                dict(
                    block=i + 1,
                    method=method,
                    raw_rows=len(block),
                    unique_timestamps=len(t),
                    duplicate_rows=int(np.sum(counts - 1)),
                    negative_group_count=int(np.sum(data[:, 2] < 0)),
                    inside_raw_count=int(np.sum(valid[a:b])),
                    all_inside_timestamp_count=int(np.sum(ok)),
                    raw_duration_s=float(t[-1] - t[0]),
                    raw_signed=signed,
                    raw_nonnegative=clipped,
                    map_valid_segment_count=len(runs),
                    map_valid_intervals=intervals,
                    map_valid_duration_s=sum(t[j - 1] - t[k] for k, j in runs),
                    compared_segment_energy_j={k: float(v) for k, v in scope_energy.items()},
                    comparison_native_exact_max_k=native_max,
                    comparison_energy_balance_max_j=energy_max,
                    longest_valid_segment=dict(
                        groups=longest[1] - longest[0],
                        duration_s=float(t[longest[1] - 1] - t[longest[0]]),
                        **longest_result,
                    ),
                )
            )
    return dict(
        source="Katz author Appendix A dynamometer data and get_motor_performance.m",
        author_commit=AUTHOR_COMMIT,
        author_tree=AUTHOR_TREE,
        source_pins=pins,
        historical_thesis_pdf_sha256=SOURCE_PDF_SHA256,
        exact_thesis_pdf_supplied_this_run=source_pdf is not None,
        source_thermal_R_K_W=RTH,
        source_thermal_C_J_K=CTH,
        source_ambient_C=AMBIENT,
        raw_total_rows=len(raw),
        native_thermal_intervals=sum(
            (r["unique_timestamps"] - 1) * 2 + 4 * r["map_valid_intervals"] for r in rows
        ),
        duplicate_timestamp_rows=int(
            sum(r["duplicate_rows"] for r in rows if r["method"] == "mean")
        ),
        time_reset_first_row_1indexed=33589,
        original_row_negative_net_loss_count=int(
            np.sum(raw[:, 3] * raw[:, 4] - raw[:, 1] * raw[:, 2] < 0)
        ),
        map_interpolation_max_w=interp_error,
        rows=rows,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--author-repo", required=True)
    p.add_argument("--source-pdf")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    Path(a.out).write_text(
        json.dumps(run(a.author_repo, a.source_pdf), indent=2, sort_keys=True) + "\n"
    )
